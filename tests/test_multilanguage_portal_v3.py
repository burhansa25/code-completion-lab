"""New multi-language portal tests; all offline and synthetic."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmark.languages import LANGUAGES, extension_for, label_for
from benchmark.mapping import convert_structure, convert_token, mapping_provenance
from benchmark.mapping_audit import audit_languages
from benchmark.cases import fixed_prefix
from benchmark.cli import discover_sources
import run


class TestMultilanguagePortal(unittest.TestCase):
    def test_01_nine_languages(self):
        self.assertEqual(len(LANGUAGES), 9)
        self.assertNotIn('typescript', LANGUAGES)

    def test_02_extensions(self):
        self.assertEqual(extension_for('cpp'), '.cpp')
        self.assertEqual(extension_for('ruby'), '.rb')
        self.assertEqual(label_for('smallbasic'), 'Microsoft Small Basic')

    def test_03_unapproved_token_not_guessed(self):
        label, status = convert_token('foo_token1', {}, {})
        self.assertEqual((label,status), ('foo_token1','needs_review'))

    def test_04_manual_mapping_requires_approval(self):
        with self.assertRaisesRegex(ValueError, 'status'):
            convert_token('x_token1', {}, {'x_token1': 'foo'})

    def test_05_manual_mapping_verified(self):
        self.assertEqual(convert_token('x_token1', {}, {'x_token1':{'label':'while','status':'verified'}}), ('while', None))

    def test_06_mapping_retains_raw_grammar(self):
        before='x_token1 + identifier'
        after, warnings = convert_structure(before, {}, {'x_token1':{'label':'while','status':'verified'}})
        self.assertEqual(after, 'while + identifier')
        self.assertEqual(before, 'x_token1 + identifier')
        self.assertEqual(warnings, [])

    def test_07_manual_unapproved_stays_pending(self):
        after, warnings = convert_structure('x_token1', {}, {'x_token1':{'label':'foo','status':'needs_review'}})
        self.assertEqual(after, 'x_token1')
        self.assertEqual(warnings[0]['status'], 'needs_review')

    def test_08_fixed_prefix_no_truncation(self):
        class Fake:
            def encode(self, x): return list(x.encode('utf-8'))
            def decode_tokens_bytes(self, ids): return [bytes((i,)) for i in ids]
        self.assertEqual(fixed_prefix('abcdef', 10, encoder=Fake()), 'abcdef')

    def test_09_fixed_prefix_preserves_tail(self):
        class Fake:
            def encode(self, x): return list(x.encode('utf-8'))
            def decode_tokens_bytes(self, ids): return [bytes((i,)) for i in ids]
        self.assertEqual(fixed_prefix('abcdef', 3, encoder=Fake()), 'def')

    def test_10_portal_defaults_to_dry_run(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            batch = root / 'results/prepared/python'
            batch.mkdir(parents=True)
            (batch / 'summary.json').write_text('{}')
            with patch('run.REPO', root), patch('run.benchmark_main', return_value={'requests': 9}) as main:
                self.assertEqual(run.main(['--language','python']), 0)
            self.assertEqual(main.call_args.args[0], 'python')
            self.assertIn('--dry-run', main.call_args.args[1])
            self.assertTrue(main.call_args.kwargs['plan_only'])

    def test_11_hj_generic_batch_checks_hash(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            folder=root/'files'/'one'
            folder.mkdir(parents=True)
            payload=json.dumps({'case_id':'id','status':'prepared'})+'\n'
            path=folder/'cases.jsonl'
            path.write_text(payload)
            import hashlib
            data={'language':'python','reports':1,'files_prepared':1,'failures':[],
                  'files':[{'source':'sample.py','cases':'files/one/cases.jsonl',
                            'cases_sha256':hashlib.sha256(payload.encode()).hexdigest(),
                            'counts':{'llm_positions':1}}]}
            (root/'summary.json').write_text(json.dumps(data))
            self.assertEqual(discover_sources('python','smoke',None,None,root)[0][0], 'sample.py')
            path.write_text('tampered')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                discover_sources('python','smoke',None,None,root)


if __name__ == '__main__':
    unittest.main()
