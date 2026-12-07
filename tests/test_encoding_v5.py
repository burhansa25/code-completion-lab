import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmark.hj_adapter import references_at
from benchmark.cases import context_parts
from benchmark import hj_adapter as prep


class EncodingTests(unittest.TestCase):
    def test_reference_byte_offsets(self):
        raw = b'//\x92\nx="\xd7";'
        valid, rejected = references_at([{'candidate': 'string', 'candidate_text': '"×"'}], raw, 6, 'cp1252')
        self.assertEqual(valid[0]['end_byte_from_text'], 9)
        self.assertFalse(rejected)
        self.assertFalse(references_at([{'candidate': 'string', 'candidate_text': '"×"'}], raw, 6)[0])

    def test_unrepresentable_reference_rejected(self):
        valid, rejected = references_at([{'candidate': 'x', 'candidate_text': '한'}], b'x', 0, 'cp1252')
        self.assertFalse(valid)
        self.assertEqual(len(rejected), 1)

    def test_prefix_validation_and_legacy(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/'a.cpp'
            for raw, enc in [(b'//\x92\nx', 'cp1252'), ('//’\nx'.encode(), 'utf-8')]:
                p.write_bytes(raw)
                case = {'language': 'cpp', 'source_path': str(p), 'source_sha256': hashlib.sha256(raw).hexdigest(), 'cursor_byte': len(raw)-1, 'prefix': raw[:-1].decode(enc), 'case_id': 'test'}
                if enc != 'utf-8':
                    case['provenance'] = {'source_encoding': enc}
                self.assertEqual(context_parts(case, 'full', 'prefix'), (case['prefix'], None))
                case['prefix'] += 'x'
                with self.assertRaises(ValueError):
                    context_parts(case, 'full', 'prefix')

    def test_preparer_original_bytes_and_provenance(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            raw = b'//\x92\nx="\xd7";'
            (root/'a.cpp').write_bytes(raw)
            (root/'a.cpp.json').write_text(json.dumps({'6': [{'candidate': 'string', 'candidate_text': '"×"'}]}))
            (root/'db.json').write_text('{}')
            for n in ('grammar.so', 'exe'):
                (root/n).write_bytes(b'mock')
            args = ['prepare_hj_benchmark.py', '--language', 'cpp', '--source-dir', td, '--reference-dir', td, '--grammar', str(root/'grammar.so'), '--executable', str(root/'exe'), '--database', str(root/'db.json'), '--file', 'a.cpp', '--output', str(root/'out.jsonl'), '--source-encoding', 'cp1252']
            with patch('sys.argv', args), patch.object(prep, 'retrieve', return_value=([1], [{'structure': 'string', 'frequency': 1}])) as retrieve:
                self.assertEqual(prep.main(), 0)
                self.assertEqual(retrieve.call_args.args[3:5], (root/'a.cpp', 6))
            row = json.loads((root/'out.jsonl').read_text())
            self.assertEqual(row['provenance']['source_encoding'], 'cp1252')
            self.assertEqual(row['references'][0]['end_byte_from_text'], 9)
            self.assertEqual((root/'a.cpp').read_bytes(), raw)
            self.assertEqual(context_parts(row, 'full', 'prefix')[0], raw[:6].decode('cp1252'))

if __name__ == '__main__':
    unittest.main()
