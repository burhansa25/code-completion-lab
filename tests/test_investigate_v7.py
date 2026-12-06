import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from benchmark_v2 import investigate as inv
from benchmark_v2.investigation_viewer import write_viewer, js_json
from benchmark_v2.scoring import sha_file
from test_length_report_v6f import FakeBLEU
import test_length_report_v6f as fixtures


class BehaviorTests(unittest.TestCase):
    def measure(self,pred,ref='a b'):
        c=dict(case_id='a',source_relative='a.c',cursor_byte=1,references=[{'text':ref,'structure':'x'}],conditions=[{'condition':'ideal_guidance','structure':'x'}])
        r=dict(case_id='a',task_id='t',condition='without_guidance',repetition=1,content=pred,references=c['references'],status='ok',payload={'messages':[{'content':'prompt'}]})
        return inv.measure(r,c,FakeBLEU())
    def test_behaviors_and_metrics(self):
        for pred,behavior in [('a b','exact_completion'),('a b c','correct_prefix_extra'),('a','correct_incomplete'),('b a','incorrect_prediction'),('','empty_output')]:
            r=self.measure(pred)
            self.assertEqual(r['behavior_category'],behavior)
        r=self.measure('a'); self.assertEqual(r['capped_precision'],100); self.assertEqual(r['capped_recall'],50)
        self.assertAlmostEqual(r['capped_f1'],200/3)
        r=self.measure('b a'); self.assertEqual(r['capped_precision'],100); self.assertEqual(r['exact_prefix_match'],0); self.assertEqual(r['first_token_match'],0)
        r=self.measure('a b c'); self.assertEqual(r['exact_prefix_match'],100); self.assertEqual(r['removed_tokens'],'["c"]')
    def test_empty_reference_rejected(self):
        with self.assertRaisesRegex(ValueError,'Empty tokenized reference'): self.measure('a',' ')
    def test_js_data_escape(self):
        self.assertNotIn('<',js_json('</script><img>'))


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        # Reuse v6f's complete fixture without rerunning its test methods.
        self.fixture=fixtures.LengthReportTests(methodName='test_offline_report_preserves_raw_and_aggregates_per_cursor')
        self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.fixture.build_report(); self.run=self.fixture.run
    def test_full_readonly_investigation(self):
        before={p:sha_file(p) for p in self.run.rglob('*') if p.is_file()}
        rows,parity,audit=inv.read_run(self.run,'c','luna',FakeBLEU(),2,20)
        self.assertEqual(audit['n_tasks'],20); self.assertEqual(len(parity),2)
        cases,behavior=inv.summarize(rows)
        self.assertEqual(len(cases),2)
        self.assertEqual(sum(r['n_outputs'] for r in behavior),20)
        self.assertEqual([c['top3_oracle_capped_precision'] for c in cases],[100,100])
        self.assertEqual([c['top3_oracle_capped_precision_rank'] for c in cases],[1,2])
        self.assertEqual([c['delta_ideal_capped_precision'] for c in cases],[-50,-50])
        self.assertEqual(len(inv.representative(cases)),4)
        with tempfile.TemporaryDirectory() as d:
            write_viewer(d,rows,cases,inv.representative(cases))
            self.assertTrue((Path(d)/'investigation_report.html').is_file())
            self.assertTrue((Path(d)/'viewer_data/c-luna.js').is_file())
        self.assertEqual(before,{p:sha_file(p) for p in before})
        self.assertEqual(len(self.fixture.calls),20)
    def test_tampered_raw_log_fails(self):
        path=next(self.run.rglob('responses.jsonl')); path.write_text(path.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'Input checksum mismatch'): inv.read_run(self.run,'c','luna',FakeBLEU(),2,20)
    def test_tampered_derived_report_fails(self):
        path=self.run/'analysis/rq2_length_by_task.csv'; path.write_text(path.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'Length report checksum mismatch'): inv.read_run(self.run,'c','luna',FakeBLEU(),2,20)
    def test_duplicate_accepted_fails_even_with_updated_hashes(self):
        folder=self.fixture.groups[0][1]; path=folder/'responses.jsonl'; path.write_text(path.read_text()+path.read_text().splitlines()[0]+'\n')
        sm=folder/'scores_meta.json'; meta=json.loads(sm.read_text()); meta['responses_sha256']=sha_file(path); sm.write_text(json.dumps(meta))
        lm=self.run/'analysis/rq2_length_meta.json'; meta=json.loads(lm.read_text()); meta['inputs'][folder.name].update(responses_sha256=sha_file(path),scores_meta_sha256=sha_file(sm)); lm.write_text(json.dumps(meta))
        with self.assertRaisesRegex(ValueError,'Duplicate accepted responses'): inv.read_run(self.run,'c','luna',FakeBLEU(),2,20)
