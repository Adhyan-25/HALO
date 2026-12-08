import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

import app
import providers


MODEL = "fixture/model:free"
PRICES = dict.fromkeys(providers.ZERO_PRICE_FIELDS, "0")
ROW = {"id": MODEL, "pricing": PRICES, "architecture": {
    "input_modalities": ["text"], "output_modalities": ["text"],
}}


class OpenRouterTests(unittest.TestCase):
    def test_validation_uses_key_metadata_only(self):
        with patch.object(providers, "_openrouter_metadata") as get, patch.object(providers, "_relay_request") as relay:
            get.return_value = {"data": {"is_free_tier": False, "limit_remaining": 90, "label": "private"}}
            self.assertEqual(providers.openrouter_key_status("fixture-key"), {"state": "validated"})
            get.assert_called_once_with("/key", "fixture-key")
            get.side_effect = urllib.error.HTTPError("", 401, "", {}, None)
            self.assertEqual(providers.openrouter_key_status("fixture-key"), {"state": "rejected"})
            get.side_effect = TimeoutError()
            self.assertEqual(providers.openrouter_key_status("fixture-key"), {"state": "unavailable"})
            relay.assert_not_called()

    def test_zero_cost_fails_closed(self):
        with patch.object(providers, "_openrouter_metadata") as get, patch.object(providers, "_relay_request") as relay:
            for provider, model in [("groq", MODEL), ("openrouter", "~fixture/model:free"), ("openrouter", "fixture/model")]:
                with self.assertRaisesRegex(ValueError, "Strict Zero Cost"):
                    providers.relay_stage(provider, model, "Test", 100, api_key="fixture", strict_zero_cost=True)
            get.assert_not_called()
            for pricing in [{"prompt": "0", "completion": "0"}, {**PRICES, "request": "0.01"}, {**PRICES, "overrides": [{}]}]:
                get.return_value = {"data": [{**ROW, "pricing": pricing}]}
                with self.assertRaisesRegex(ValueError, "Strict Zero Cost"):
                    providers.relay_stage("openrouter", MODEL, "Test", 100, api_key="fixture")
            relay.assert_not_called()

    def test_guarded_body_and_usage(self):
        with patch.object(providers, "_openrouter_metadata", return_value={"data": [ROW]}) as get, patch.object(
            providers, "_relay_request", return_value={"usage": {"prompt_tokens": 7, "completion_tokens": 2}}
        ) as relay:
            for model in (MODEL, "openrouter/free"):
                result = providers.relay_stage("openrouter", model, "Test", 100, api_key="fixture")
                self.assertEqual(result["input_tokens"], 7)
                body = relay.call_args.args[3]
                self.assertEqual(body["model"], model)
                self.assertFalse(body["provider"]["allow_fallbacks"])
                self.assertTrue(all(value == 0 for value in body["provider"]["max_price"].values()))
                self.assertIn({"id": "web", "enabled": False}, body["plugins"])
                self.assertNotIn("models", body)
            get.assert_called_once_with("/models")

    def test_desktop_handler_validates_without_inference_and_blocks_legacy_live(self):
        with tempfile.TemporaryDirectory() as storage, patch.object(app, "DATA", app.Path(storage)), patch.object(
            app, "discover_local_model"
        ), patch.object(app, "openrouter_key_status", return_value={"state": "validated"}) as validate, patch.object(
            app, "relay_stage"
        ) as relay:
            server = app.create_server(0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            def post(path, data):
                request = urllib.request.Request(
                    f"http://127.0.0.1:{server.server_port}{path}", json.dumps(data).encode(),
                    {"Content-Type": "application/json"},
                )
                return urllib.request.urlopen(request, timeout=5)
            try:
                with post("/api/relay", {"action": "validate_openrouter_key", "api_key": "fixture"}) as response:
                    self.assertEqual(json.load(response), {"state": "validated"})
                validate.assert_called_once_with("fixture")
                for path, data in [
                    ("/api/relay", {"provider": "openrouter", "model": "openrouter/free", "models": ["paid/model"]}),
                    ("/api/run", {"mode": "live", "strict_zero_cost": True, "goal": "Test", "notes": "Source"}),
                ]:
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        post(path, data)
                    self.assertEqual(error.exception.code, 400)
                relay.assert_not_called()
            finally:
                server.shutdown()
                thread.join()
                server.server_close()
