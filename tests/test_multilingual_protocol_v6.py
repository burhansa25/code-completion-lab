import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmark.cases import prepare_case, hash_bytes
from benchmark.pilot import stratified_pilot
from benchmark.top20_audit import audit_language
from benchmark import cli
from benchmark import reporting as rq2_report
import run


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hash_bytes(data)


def json_write(path, obj):
    return write(path, json.dumps(obj).encode())


def fixture(root, k=7, unresolved=False, blank_rank=None):
    source = root / 'src.cpp'
    raw = b'//\x92\nx;'
    source_sha = write(source, raw)
    dbpath = root / 'db.json'
    pool = [{'structure': ('' if i == blank_rank else 'unknown_token1' if unresolved and i == 4 else f'g{i}'), 'frequency': k-i+1} for i in range(1, k+1)]
    db_sha = json_write(dbpath, {'1': [{'key': x['structure'], 'value': x['frequency']} for x in pool]})
    target = pool[min(k, 5)-1]['structure']
    ref = {'text':'x', 'structure':target, 'start_byte':4, 'end_byte_from_text':5,
           'retrieval_rank':min(k,5), 'collection_state_id':1}
    report = root / 'report.json'
    report_sha = json_write(report, {'4':[{'candidate_text':'x','candidate':target,'state_id':1}]})
    auto, manual = root/'auto.json', root/'manual.json'
    auto_sha, manual_sha = json_write(auto, {}), json_write(manual, {})
    case = {'case_id':'one','language':'cpp','status':'prepared','source_path':str(source),
            'source_relative':'src.cpp','source_sha256':source_sha,'cursor_byte':4,
            'prefix':raw[:4].decode('cp1252'),'references':[ref], 'states':[1],
            'candidate_count':k, 'top_candidates':pool[:3], 'mapping_policy':'hj-manual-v1',
            'token_mapping_path':str(auto), 'token_mapping_sha256':auto_sha,
            'manual_mapping_path':str(manual), 'manual_mapping_sha256':manual_sha,
            'reference_path':str(report), 'reference_sha256':report_sha,
            'provenance':{'source_encoding':'cp1252','database_path':str(dbpath),'database_sha256':db_sha}}
    batch = root/'batch'
    path = batch/'files/one/cases.jsonl'
    payload = (json.dumps(case)+'\n').encode()
    case_sha = write(path,payload)
    summary = {'language':'cpp','reports':1,'files_prepared':1,'failures':[],
               'totals':{'llm_positions':1}, 'files':[{'source':'src.cpp','cases':'files/one/cases.jsonl',
                      'cases_sha256':case_sha,'counts':{'llm_positions':1}}]}
    summary_sha = json_write(batch/'summary.json',summary)
    profile = {'summary_sha256':summary_sha,'eligible_cases':1,
               'retrieval_hit_rate':{str(n):{'hits':int(min(k,5)<=n)} for n in (1,3,20)}}
    return case, batch, path, profile


class ProtocolTests(unittest.TestCase):
    def test_adaptive_pool_and_legacy(self):
        for n in (3,7,20,23):
            with tempfile.TemporaryDirectory() as d:
                case,*_ = fixture(Path(d),n)
                built=prepare_case(case,top_k=20,context='full',profile='fragment-v2')
                self.assertEqual(built['effective_top_k'],min(n,20))
                self.assertEqual(built['planned_api_requests'],6+min(n,20))
                self.assertEqual(len(built['candidate_pool']),min(n,20))
                self.assertIn('upto20',built['prompt_profile'])
                if n < 20:
                    with self.assertRaises(ValueError):
                        prepare_case(case,top_k=20,context='full',profile='fragment-v1')

    def test_skip_raw_empty_preserve_ranks(self):
        with tempfile.TemporaryDirectory() as d:
            case, batch, _, profile = fixture(Path(d), 23, blank_rank=15)
            built = prepare_case(case, top_k=20, context='full', profile='fragment-v2')
            self.assertEqual(len(built['candidate_pool']), 20)
            self.assertEqual(built['skipped_guidance'], [{'rank':15,'reason':'raw_empty_structure'}])
            self.assertEqual(built['planned_api_requests'],25)
            self.assertEqual(built['planned_guided_ranks'],[r for r in range(1,21) if r != 15])
            from benchmark.engine import build_tasks
            from benchmark.providers import MODELS
            tasks = build_tasks([built], MODELS['grok'], temperature=0, max_tokens=64)
            self.assertEqual(len(tasks),25)
            self.assertNotIn('guided_rank_15', [t['condition'] for t in tasks])
            self.assertIn('guided_rank_20', [t['condition'] for t in tasks])
            scores = [{'condition': c['condition'], 'repetition': str(i+1),
                       'sacrebleu_unigram_precision': str(int(c['condition'].rsplit('_',1)[1]) if c['condition'].startswith('guided_rank_') else 25)}
                      for c in built['conditions'] for i in range(c['repetitions'])]
            metric = 'sacrebleu_unigram_precision'
            self.assertEqual(rq2_report.aggregate_case(built,scores,metric,3)['WithinTop20Guide'],20)
            self.assertIsNone(rq2_report.aggregate_case(built,[r for r in scores if r['condition'] != 'guided_rank_16'],metric,3)['WithinTop20Guide'])
            with self.assertRaisesRegex(ValueError,'unplanned guided rank'):
                rq2_report.aggregate_case(built,scores+[{'condition':'guided_rank_15',metric:'99'}],metric,3)
            audited = audit_language(batch,'cpp',profile)['counts']
            self.assertEqual(audited['skippable_raw_empty_candidates'],1)
            self.assertEqual(audited['requests_per_model_after_skip'],25)
            built['planned_guided_ranks'].remove(16)
            with self.assertRaisesRegex(ValueError,'Invalid skipped guidance metadata'):
                rq2_report.aggregate_case(built,scores,metric,3)

    def test_blank_top3_remains_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            case,*_ = fixture(Path(d),7,blank_rank=2)
            with self.assertRaisesRegex(ValueError,'Unsafe blank retrieved guidance'):
                prepare_case(case,top_k=20,context='full',profile='fragment-v2')

    def test_cp1252_sampling(self):
        with tempfile.TemporaryDirectory() as d:
            case,_,path,_=fixture(Path(d))
            groups=stratified_pilot('cpp',[('src.cpp',path)],size=1)
            self.assertEqual(groups[0][1][0]['case_id'],case['case_id'])

    def test_top20_missing_rank_not_scored(self):
        with tempfile.TemporaryDirectory() as d:
            case,*_=fixture(Path(d),7)
            case=prepare_case(case,top_k=20,context='full',profile='fragment-v2')
            scores=[]
            for c in case['conditions']:
                for i in range(c['repetitions']):
                    label=c['condition']
                    value=int(label.rsplit('_',1)[1])*10 if label.startswith('guided_rank_') else 25
                    scores.append({'condition':label,'repetition':str(i+1),'sacrebleu_unigram_precision':str(value)})
            a=rq2_report.aggregate_case(case,scores,'sacrebleu_unigram_precision',3)
            self.assertEqual((a['WithTop1Guide'],a['WithinTop3Guide'],a['WithinTop20Guide']),(10,30,70))
            a=rq2_report.aggregate_case(case,[r for r in scores if r['condition']!='guided_rank_7'],'sacrebleu_unigram_precision',3)
            self.assertIsNone(a['WithinTop20Guide'])
            self.assertIn('top20=incomplete',a['status'])

    def test_actual_rank_mapping_audit(self):
        with tempfile.TemporaryDirectory() as d:
            _,batch,_,profile=fixture(Path(d),7)
            r=audit_language(batch,'cpp',profile)
            self.assertEqual(r['counts']['eligible'],1)
            self.assertEqual(r['counts']['encoding_cp1252'],1)
            self.assertEqual(r['counts']['requests_per_model'],13)
            self.assertEqual(r['unresolved_tokens'],{})

    def test_unresolved_rank4_detected(self):
        with tempfile.TemporaryDirectory() as d:
            _,batch,_,profile=fixture(Path(d),7,unresolved=True)
            r=audit_language(batch,'cpp',profile)
            self.assertEqual(r['counts']['unresolved_mapping_cases'],1)
            self.assertIn('unknown_token1',r['unresolved_tokens'])

    def test_changed_candidate_db_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            _,batch,_,profile=fixture(Path(d),7)
            (Path(d)/'db.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'Hash mismatch'):
                audit_language(batch,'cpp',profile)

    def test_portal_defaults_and_paid_guard(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            batch=root/'results/sb-full-multilang-v3'
            batch.mkdir(parents=True)
            (batch/'summary.json').write_text('{}')
            with patch('run.REPO',root), patch('run.benchmark_main',return_value={'requests': 9}) as main:
                run.main(['--language','smallbasic','--dataset','historical'])
                args=main.call_args.args[1]
                self.assertEqual(args[args.index('--top-k')+1],'20')
                self.assertEqual(args[args.index('--context-token-budget')+1],'128')
                self.assertTrue(args[args.index('--batch-dir')+1].endswith('sb-full-multilang-v3'))
                with self.assertRaises(SystemExit):
                    run.main(['--language','cpp','--stage=all'])

    def test_ideal_stats(self):
        from benchmark.stats import paired_rows
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'cases.csv'
            path.write_text('case_id,source_relative,status,metric,WithoutGuide,WithIdealGuide\n'
                            'a,a.cpp,complete,sacrebleu_unigram_precision,20,70\n')
            self.assertEqual(paired_rows(path,'sacrebleu_unigram_precision','ideal')[0][2],50)

    def test_cli_adaptive_offline(self):
        with tempfile.TemporaryDirectory() as d:
            _,batch,_,_=fixture(Path(d),7)
            with patch('benchmark.cli.run_one_group') as engine:
                result=cli.main('cpp',['--scope','smoke','--stage','prepare','--dry-run',
                    '--batch-dir',str(batch),'--profile','fragment-v2','--context','full','--top-k','20',
                    '--output-root',str(Path(d)/'out')])
                self.assertEqual(result,0)
                engine.assert_not_called()
                self.assertFalse((Path(d)/'out').exists())

if __name__=='__main__':
    unittest.main()
