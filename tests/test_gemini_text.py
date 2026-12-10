import unittest
from unittest.mock import patch

import providers


class GeminiTextTest(unittest.TestCase):
    def test_exact_model_contract_and_strict_zero_cost(self):
        models = ("gemini-3.5-flash-lite", "gemini-2.5-flash")
        answer = '{"answer":"Hi!"}'
        with patch.object(providers, "_relay_request", return_value={
            "candidates": [{"content": {"parts": [{"text": answer}]}}],
        }) as request:
            with self.assertRaisesRegex(ValueError, "Strict Zero Cost"):
                providers.relay_stage("gemini", models[0], "Hi", 128, api_key="fixture", strict_zero_cost=True)
            request.assert_not_called()
            for model in models:
                result = providers.relay_stage("gemini", model, "Hi", 128, api_key="fixture")
                provider, url, headers, body, selected = request.call_args.args
                self.assertEqual((provider, selected), ("gemini", model))
                self.assertEqual(url, f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent")
                self.assertEqual(headers["x-goog-api-key"], "fixture")
                config = {"maxOutputTokens": 128, "responseMimeType": "application/json"}
                if model == models[1]:
                    config["temperature"] = 0
                self.assertEqual(body, {"contents": [{"role": "user", "parts": [{"text": "Hi"}]}], "generationConfig": config})
                self.assertEqual(result["text"], answer)
                self.assertEqual(result["model"], model)


if __name__ == "__main__":
    unittest.main()
