"""Offline integration checks for the secondary length report.

A tiny deterministic whitespace-token metric double exercises pipeline logic
without network or optional packages; real SacreBLEU parity is tested separately
when the dependency is installed.
"""
from collections import Counter
import csv
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from benchmark_v2 import cli, engine, length_audit as la
from benchmark_v2.cases import sha_obj
from benchmark_v2.providers import MODELS
from benchmark_v2.scoring import sha_file
from benchmark_v2.__main__ import main as utilities
from tools import rq2_report as rq


class FakeBLEU:
    def __init__(self, **kwargs):
        self.tokenizer = lambda s: s

    def sentence_score(self, prediction, references):
        tokens = prediction.split()
        overlap = sum((Counter(tokens) & Counter(references[0].split())).values())
        score = 100 * overlap / len(tokens) if tokens else 0.0
        return types.SimpleNamespace(precisions=[score], score=score)


HAS_BLEU = importlib.util.find_spec('sacrebleu') is not None


def fake_bleu_modules():
    root = types.ModuleType('sacrebleu')
    root.__version__ = 'test-double'
    metrics = types.ModuleType('sacrebleu.metrics')
    metrics.BLEU = FakeBLEU
    root.metrics = metrics
    return {'sacrebleu': root, 'sacrebleu.metrics': metrics}


class LengthReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.run = self.root / 'c/luna/study/frozen'
        self.config = dict(scope='study', study_size=2, temperature=.5,
                           max_tokens=512, delay=0, ideal_repetitions=3)
        self.model = MODELS['luna']
        self.calls = []
        self.groups = []
        self.cases = {}
        self.modules = patch.dict(sys.modules, fake_bleu_modules())
        self.modules.start()
        self.addCleanup(self.modules.stop)
        self.env = patch.dict('os.environ', {self.model['key_env']: 'fake-key'})
        self.env.start()
        self.addCleanup(self.env.stop)
        for index, ident in enumerate(('a', 'b'), 1):
            source = ident + '.c'
            ranks = [1, 2, 3, 5]  # rank 4 is intentionally skipped
            conditions = []
            for cond, count in [('without_guidance', 3), ('ideal_guidance', 3)] + [(f'guided_rank_{r}', 1) for r in ranks]:
                conditions.append({'condition': cond, 'repetitions': count,
                    'prompt': f'{ident}|{cond}', 'structure': 'x'})
            case = dict(case_id=ident, cursor_byte=index, source_relative=source, language='c',
                prompt_profile='fragment-v2', experiment_version='v6c-multilang-top20',
                references=[{'text': 'a b', 'retrieval_rank': 2}], candidate_count=5,
                candidate_pool=[{'structure': s} for s in ['one','two','three','','five']],
                requested_top_k=20, effective_top_k=5, planned_guided_ranks=ranks,
                skipped_guidance=[{'rank':4,'reason':'raw_empty_structure'}],
                planned_api_requests=10, conditions=conditions)
            self.cases[ident] = case
            folder = self.run / 'files' / ident
            path = folder / 'cases.jsonl'
            cli.safe_write_cases(path, [case], {**self.config, 'source': source})
            self.groups.append((path, folder))
            with redirect_stdout(io.StringIO()):
                engine.run_one_group(folder, path, self.model, self.config, yes=True, api_fn=self.fake_api)
        selected = [{'source':c['source_relative'], 'case_id':c['case_id'], 'cursor_byte':c['cursor_byte']}
                    for c in self.cases.values()]
        (self.run/'cohort.json').write_text(json.dumps({'selected':selected, 'selection_sha256':sha_obj(selected)}))
        with redirect_stdout(io.StringIO()):
            rq.main(['--cases', *[str(p) for p,d in self.groups], '--scores',
                *[str(d/'scores.csv') for p,d in self.groups], '--out', str(self.run/'analysis')])

    def fake_api(self, model, payload):
        ident, cond = payload['messages'][0]['content'].split('|')
        self.calls.append((ident, cond))
        predictions = {'without_guidance':'a b x x', 'ideal_guidance':'a x',
                       'guided_rank_1':'a b x x' if ident=='a' else 'x y',
                       'guided_rank_2':'x y' if ident=='a' else 'a b x x',
                       'guided_rank_3':'x y', 'guided_rank_5':'a x'}
        finish = 'length' if cond=='guided_rank_2' and ident=='b' else 'stop'
        return {'choices':[{'message':{'content':predictions[cond]}, 'finish_reason':finish}]}

    def build_report(self):
        with redirect_stdout(io.StringIO()):
            return la.report(self.run)

    def test_offline_report_preserves_raw_and_aggregates_per_cursor(self):
        before = {p:sha_file(p) for p in self.run.rglob('*') if p.is_file()}
        _, table = self.build_report()
        self.assertEqual(len(self.calls),20)
        self.assertEqual(before,{p:sha_file(p) for p in before})
        for metric in la.METRICS:
            self.assertEqual(sum(r['metric']==metric for r in table),15)
        vals = {(r['metric'],r['condition']):r['score_pct'] for r in table if r['aggregation']=='paired_micro'}
        self.assertEqual(vals[la.RAW,'WithoutGuide'],50)
        self.assertEqual(vals[la.CAP,'WithoutGuide'],100)
        self.assertEqual(vals[la.CAP,'WithIdealGuide'],50)
        self.assertEqual(vals[la.CAP,'WithTop1Guide'],50)
        # Each rank wins on a different cursor: max of mean ranks would give 50.
        self.assertEqual(vals[la.CAP,'WithinTop3Guide'],100)
        self.assertEqual(vals[la.CAP,'WithinTop20Guide'],100)
        out=self.run/'analysis'
        with (out/'rq2_length_diagnostics.csv').open(newline='') as f:
            diagnostics={r['condition']:r for r in csv.DictReader(f)}
        self.assertEqual(diagnostics['all_retrieved_outputs']['n_outputs'],'8')
        self.assertEqual(diagnostics['all_retrieved_outputs']['token_limited_count'],'1')
        self.assertEqual(diagnostics['without_guidance']['over_length_count'],'6')
        self.assertFalse('guided_rank_4' in diagnostics)
        self.assertEqual(json.loads((out/'rq2_length_meta.json').read_text())['n_tasks'],20)
        self.build_report()  # idempotent derived reporting
        self.assertEqual(before,{p:sha_file(p) for p in before})

    def test_missing_response_fails_even_if_metadata_updated(self):
        _, folder = self.groups[0]
        path = folder/'responses.jsonl'
        path.write_text('\n'.join(path.read_text().splitlines()[:-1])+'\n')
        meta_path=folder/'scores_meta.json'
        meta=json.loads(meta_path.read_text())
        meta['responses_sha256']=sha_file(path)
        meta_path.write_text(json.dumps(meta))
        with self.assertRaisesRegex(ValueError,'Incomplete tasks'):
            self.build_report()
        self.assertFalse((self.run/'analysis/rq2_length_table.csv').exists())

    def test_modified_score_detected(self):
        _,folder=self.groups[0]
        path=folder/'scores.csv'
        path.write_text(path.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'checksum mismatch'):
            self.build_report()

    def test_missing_whole_group_detected_by_cohort(self):
        import shutil
        shutil.rmtree(self.groups[0][1])
        with self.assertRaisesRegex(ValueError,'cohort identity'):
            self.build_report()

    def test_results_length_display_and_modified_sidecar(self):
        self.build_report()
        args=['results','--root',str(self.root),'--scope','study','--metric','length']
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(utilities(args),0)
        self.assertIn('Oracle reference-length-capped',output.getvalue())
        path=self.run/'analysis/rq2_length_table.csv'
        path.write_text(path.read_text()+'\n')
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(utilities(args),1)
        self.assertIn('WARNING: skipping length report',output.getvalue())
        self.assertIn('No verified capped reports',output.getvalue())

    def test_automatic_adaptive_cli_report(self):
        from test_multilingual_protocol_v6 import fixture
        _,batch,path,_ = fixture(self.root/'native_fixture', 7, blank_rank=6)
        # Coverage still uses the unfiltered prepared rows, as before.
        (path.parent/'prepared.jsonl').write_bytes(path.read_bytes())
        output = self.root/'auto'
        def fake_group(dirname, cases_path, model, config, **kwargs):
            return engine.run_one_group(dirname, cases_path, model, config, yes=True,
                api_fn=lambda mdl, body: {'choices':[{'message':{'content':'x extra'},'finish_reason':'stop'}]})
        args = ['--scope','smoke','--stage','all','--yes','--no-plots','--model','luna',
                '--batch-dir',str(batch),'--profile','fragment-v2','--context','full',
                '--top-k','20','--output-root',str(output)]
        with patch.object(cli,'run_one_group',side_effect=fake_group), redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main('cpp',args),0)
        tables=list(output.glob('cpp/luna/smoke/*/analysis/rq2_length_table.csv'))
        self.assertEqual(len(tables),1)
        self.assertTrue(tables[0].with_name('rq2_table.csv').is_file())
        self.assertEqual(json.loads(tables[0].with_name('rq2_length_meta.json').read_text())['n_tasks'],12)

    def test_cap_does_not_pad_short_or_empty_outputs(self):
        rec={'case_id':'x','task_id':'y','condition':'without_guidance','status':'ok',
             'references':[{'text':'a b'}],'content':'a'}
        m=la.measure(rec,FakeBLEU())
        self.assertEqual(m[la.CAP],100)
        self.assertEqual(m['raw_prefix_exact'],0)
        self.assertEqual(m['excess_tokens'],0)
        self.assertEqual(la.measure({**rec,'content':''},FakeBLEU())[la.CAP],0)


@unittest.skipUnless(HAS_BLEU,'SacreBLEU not installed')
class RealMetricTests(unittest.TestCase):
    def test_historical_13a_metric_parity(self):
        from sacrebleu.metrics import BLEU
        bleu=BLEU(effective_order=True, tokenize='13a')
        for ref,pred in [('return count;', 'return count; } int main() {}'),
                         ('a b c', 'a'), ('a', ''), ('x &amp; y', 'x &amp; y extra')]:
            rec={'case_id':'x','task_id':'y','condition':'without_guidance','status':'ok',
                 'references':[{'text':ref}],'content':pred}
            tokens=bleu.tokenizer(pred).split()[:len(bleu.tokenizer(ref).split())]
            expected=bleu.sentence_score(' '.join(tokens),[ref]).precisions[0] if tokens else 0.0
            self.assertEqual(la.measure(rec,bleu)[la.CAP],expected)
