import unittest
from unittest.mock import patch

import providers


class ReasoningEffortTests(unittest.TestCase):
    def test_local_adapter_forwards_explicit_supported_values_and_preserves_unset(self):
        with patch.object(providers, "_relay_request", return_value={"choices": []}) as send:
            for model in ("openai/gpt-oss-20b", "openai/gpt-oss-120b"):
                for effort in ("low", "medium", "high"):
                    providers.relay_stage("groq", model, "Fixture", 900, api_key="fixture",
                                          reasoning_effort=effort)
                    self.assertEqual(send.call_args.args[3]["reasoning_effort"], effort)
            providers.relay_stage("groq", model, "Fixture", 900, api_key="fixture")
            self.assertNotIn("reasoning_effort", send.call_args.args[3])

    def test_local_adapter_rejects_unknown_and_non_groq_before_request(self):
        with patch.object(providers, "_relay_request") as send:
            for provider, model, effort in (
                ("groq", "openai/gpt-oss-20b", "max"),
                ("groq", "openai/gpt-oss-20b", False),
                ("groq", "openai/gpt-oss-20b-extra", "high"),
                ("openrouter", "openai/gpt-oss-20b", "high"),
                ("ollama", "model:latest", "high"),
            ):
                with self.subTest(provider=provider, model=model, effort=effort):
                    with self.assertRaisesRegex(ValueError, "reasoning effort"):
                        providers.relay_stage(provider, model, "Fixture", 900, api_key="fixture",
                                              reasoning_effort=effort)
            send.assert_not_called()
