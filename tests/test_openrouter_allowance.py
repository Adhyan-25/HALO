import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import Mock, patch

import app
import providers


class OpenRouterAllowanceTests(unittest.TestCase):
    def test_only_documented_allowances_cross_the_boundary(self):
        data = {
            "limit": 13.5, "limit_remaining": 0, "limit_reset": "monthly",
            "free_model_daily_requests": {"limit": 50, "remaining": 0, "used": 50, "label": "secret"},
            "label": "private", "organization_id": "private", "usage": 14, "balance": 1000,
            "effective_budget": {"remaining_usd": 1000},
        }
        with patch.object(providers, "_openrouter_metadata", return_value={"data": data}) as metadata, \
                patch.object(providers, "_relay_request") as inference:
            self.assertEqual(providers.openrouter_key_allowance("fixture-key"), {
                "state": "available", "limit": 13.5, "limit_remaining": 0, "limit_reset": "monthly",
                "free_model_daily_requests": {"limit": 50, "remaining": 0, "used": 50},
            })
            metadata.assert_called_once_with("/key", "fixture-key")
            inference.assert_not_called()

    def test_unknown_values_do_not_become_zero_or_escape(self):
        data = {"limit": float("inf"), "limit_remaining": True, "limit_reset": "private",
                "free_model_daily_requests": {"limit": 2**63, "remaining": -1, "used": "0"}}
        with patch.object(providers, "_openrouter_metadata", return_value={"data": data}):
            result = providers.openrouter_key_allowance("fixture-key")
            self.assertEqual(result, {"state": "available", "limit": None, "limit_remaining": None,
                                      "limit_reset": None, "free_model_daily_requests": {
                                          "limit": None, "remaining": None, "used": None}})
        with patch.object(providers, "_openrouter_metadata", return_value={"data": {"limit": 0}}):
            result = providers.openrouter_key_allowance("fixture-key")
            self.assertEqual(result["limit"], 0)
            self.assertIsNone(result["free_model_daily_requests"])

    def test_failed_request_and_invalid_key_do_not_use_env_or_inference(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "another-fixture"}), \
                patch.object(providers, "_openrouter_metadata") as metadata:
            for key in (None, "", "line\nbreak", "x" * 2049):
                with self.subTest(key=type(key)), self.assertRaises(ValueError):
                    providers.openrouter_key_allowance(key)
            metadata.assert_not_called()
            for value in ({"data": None}, ["bad metadata"]):
                metadata.return_value = value
                self.assertEqual(providers.openrouter_key_allowance("fixture-key")["state"], "unavailable")
            metadata.return_value = {"data": {"limit": 50, "is_management_key": True}}
            self.assertEqual(providers.openrouter_key_allowance("fixture-key")["state"], "rejected")
            for status, state in [(401, "rejected"), (403, "rejected"), (302, "unavailable"), (429, "unavailable")]:
                metadata.side_effect = urllib.error.HTTPError("", status, "unsafe detail", {}, None)
                result = providers.openrouter_key_allowance("fixture-key")
                self.assertEqual(result["state"], state)
                self.assertIsNone(result["limit"])
                self.assertNotIn("unsafe detail", str(result))

    def test_metadata_request_targets_fixed_https_get_and_rejects_redirects(self):
        fake_opener = Mock()
        context = fake_opener.open.return_value
        context.__enter__ = Mock(return_value=Mock(read=Mock(return_value=b'{"data":{"limit":0}}')))
        context.__exit__ = Mock()
        with patch.object(urllib.request, "build_opener", return_value=fake_opener) as opener:
            result = providers.openrouter_key_allowance("fixture-key")
        self.assertEqual(result["limit"], 0)
        request = fake_opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://openrouter.ai/api/v1/key")
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer fixture-key")
        self.assertIsNone(request.data)
        self.assertIsInstance(opener.call_args.args[0], providers._NoRedirect)
        self.assertIsNone(opener.call_args.args[0].redirect_request(None, None, 302, "", {}, "https://example.invalid"))

    def test_loopback_relay_requires_an_explicit_key_and_same_origin(self):
        with tempfile.TemporaryDirectory() as storage, patch.object(app, "DATA", app.Path(storage)), \
                patch.object(app, "discover_local_model"), patch.object(app, "relay_stage") as inference, \
                patch.object(providers, "_openrouter_metadata", return_value={"data": {"limit": 0}}) as metadata:
            server = app.create_server(0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            origin = f"http://127.0.0.1:{server.server_port}"
            action = {"action": "check_openrouter_allowance", "api_key": "fixture-key"}

            def post(data, request_origin=origin):
                request = urllib.request.Request(origin + "/api/relay", data=json.dumps(data).encode(),
                                                 headers={"Content-Type": "application/json", "Origin": request_origin})
                return urllib.request.urlopen(request, timeout=5)

            try:
                for payload, request_origin, status in [
                    (action, "http://other.invalid", 403),
                    ({"action": action["action"]}, origin, 400),
                    ({**action, "use_saved_connection": True}, origin, 400),
                    ({**action, "prompt": "Hi"}, origin, 400),
                ]:
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        post(payload, request_origin)
                    self.assertEqual(error.exception.code, status)
                    error.exception.close()
                metadata.assert_not_called()
                with post(action) as response:
                    self.assertEqual(response.headers["Cache-Control"], "no-store")
                    result = json.load(response)
                self.assertEqual(result["limit"], 0)
                self.assertNotIn("fixture-key", str(result))
                metadata.assert_called_once_with("/key", "fixture-key")
                inference.assert_not_called()
            finally:
                server.shutdown()
                thread.join()
                server.server_close()
