import unittest
from benchmark_v2.providers import resolve_model, payload_for

class LunaProviderTests(unittest.TestCase):
    def test_luna_payload(self):
        name, model = resolve_model("luna")
        self.assertEqual(name, "luna")
        self.assertEqual(model["key_env"], "OPENAI_API_KEY")
        self.assertEqual(payload_for(model, "prefix", 0.5, 512), {
            "model": "gpt-6-luna", "messages": [{"role": "user", "content": "prefix"}],
            "temperature": 0.5, "reasoning_effort": "none", "max_completion_tokens": 512})

    def test_legacy_alias_unchanged(self):
        name, model = resolve_model("gpt")
        self.assertEqual(name, "gpt4o")
        self.assertNotIn("reasoning_effort", payload_for(model, "prefix", 0.5, 512))
