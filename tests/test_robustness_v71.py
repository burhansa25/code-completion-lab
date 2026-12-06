import unittest
from benchmark_v2.robustness import strip_wrapper, reference_flag, prefix_overlap, evaluate
class RobustnessTests(unittest.TestCase):
    def test_complete_wrapper(self):
        self.assertEqual(strip_wrapper('```c\n  x;\n```'),('  x;','removed_outer_wrapper'))
    def test_ambiguous(self):
        for text in ('```c\nx;', 'x = "```";', 'text\n```c\nx\n```','```\nx\n```\n```\ny\n```'):
            self.assertEqual(strip_wrapper(text),(text,'ambiguous_fence'))
    def test_flags(self):
        self.assertTrue(reference_flag('"',')')); self.assertFalse(reference_flag('x','identifier')); self.assertFalse(reference_flag(' ( ) ','()'))
    def test_prefix(self):
        s='abcdefghijklmnopqrstuv'; self.assertEqual(prefix_overlap('\nPREFIX START\n'+s+'\nPREFIX END\n',s+'x'),len(s))
    def test_real_bleu(self):
        try: from sacrebleu.metrics import BLEU
        except ImportError: self.skipTest('SacreBLEU unavailable')
        result=evaluate('return x ; }','return x ;',BLEU(effective_order=True,tokenize='13a'))
        self.assertEqual(result['raw_precision'],75); self.assertEqual(result['capped_precision'],100)
