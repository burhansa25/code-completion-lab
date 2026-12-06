import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from benchmark_v2 import engine, scoring, providers, cli


class TokenLimitTests(unittest.TestCase):
    def test_status(self):
        for reason, content, expected in [('stop','abc','ok'), ('stop','','empty_completion'),
                ('length','abc','token_limited'), ('length','  ','incomplete'),
                ('content_filter','abc','incomplete'), ('tool_calls','abc','incomplete'),
                (None,'abc','incomplete')]:
            self.assertEqual(engine.response_status(reason, content), expected)

    def test_legacy_resume_both_models(self):
        for alias in ('luna','grok'):
            with self.subTest(alias=alias), tempfile.TemporaryDirectory() as d:
                root=Path(d); dest=root/'run'; source=root/'cases.jsonl'
                case={'case_id':'one','cursor_byte':1,'source_relative':'a.c',
                      'prompt_profile':'fragment-v2','experiment_version':'test',
                      'references':[{'text':'abc'}], 'conditions':[{'condition':'without_guidance',
                      'structure':None,'prompt':'test','repetitions':3}]}
                source.write_text(json.dumps(case)+'\n')
                _,model=providers.resolve_model(alias)
                cfg={'temperature':.5,'max_tokens':512,'delay':0}
                sent=[]
                def api(model,body):
                    sent.append(body)
                    return {'choices':[{'message':{'content':'abc extra'},'finish_reason':'length'}]}
                mock_score=lambda records,require_bleu=True: scoring.score_records(records,require_bleu=False)
                with patch.dict(os.environ,{model['key_env']:'fake'}), patch.object(engine,'score_records',mock_score):
                    with patch.object(engine,'response_status',return_value='incomplete'):
                        with self.assertRaises(RuntimeError):
                            engine.run_one_group(dest,source,model,cfg,yes=True,api_fn=api)
                    raw=(dest/'responses.jsonl').read_bytes()
                    result=engine.run_one_group(dest,source,model,cfg,yes=True,api_fn=api)
                    self.assertEqual(result['complete'],3)
                    self.assertEqual(len(sent),3)
                    self.assertTrue((dest/'responses.jsonl').read_bytes().startswith(raw))
                    meta=json.loads((dest/'scores_meta.json').read_text())
                    self.assertEqual(meta['token_limited_count'],3)
                    self.assertEqual(meta['response_policy'],engine.RESPONSE_POLICY)
                    self.assertEqual((dest/'scores.csv').read_text().count('token_limited'),3)
                    engine.run_one_group(dest,source,model,cfg,yes=True,api_fn=api)
                    self.assertEqual(len(sent),3)

    def test_duplicate_accepted_responses_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            base={'task_id':'one','record_type':'generation','status':'incomplete','finish_reason':'length','content':'abc'}
            (root/'responses.jsonl').write_text(json.dumps(base)+'\n'+json.dumps({**base,'status':'ok','finish_reason':'stop','content':'xyz'})+'\n')
            with self.assertRaisesRegex(ValueError,'Multiple successful'):
                engine.read_success(root,{'task_ids':['one']})

    def test_resume_flag_requires_study(self):
        with self.assertRaises(SystemExit):
            cli.main('c',['--resume-v6d','--scope','smoke','--stage','run'])
