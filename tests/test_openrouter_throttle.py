import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.client import HTTPConnection
from unittest.mock import patch

import app
import providers


class OpenRouterThrottleTests(unittest.TestCase):
    def test_desktop_relay_narrows_provider_error_without_another_call(self):
        with tempfile.TemporaryDirectory() as storage, patch.object(app, "DATA", app.Path(storage)), patch.object(
            app, "discover_local_model"
        ), patch.object(providers.urllib.request, "build_opener") as build:
            server = app.create_server(0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                build.return_value.open.side_effect = urllib.error.HTTPError(
                    "https://openrouter.ai/api/v1/chat/completions", 429, "429 fixture", {"Retry-After": "30"},
                    io.BytesIO(b'{"error":{"message":"private upstream echo","metadata":{"limit_source":"upstream_provider_shared_pool"}}}'),
                )
                conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                try:
                    conn.request("POST", "/api/relay", json.dumps({
                        "stage":"reply", "provider":"openrouter", "model":"openrouter/free",
                        "prompt":"synthetic", "api_key":"fixture", "strict_zero_cost":True,
                    }), {"Content-Type":"application/json"})
                    response = conn.getresponse()
                    self.assertEqual(response.status,429)
                    payload = json.loads(response.read())
                finally:
                    conn.close()
                self.assertEqual(payload["code"], "OPENROUTER_THROTTLED")
                self.assertEqual(payload["rate_limit_scope"], "upstream")
                self.assertEqual(payload["retry_after_seconds"], 30)
                self.assertNotIn("private upstream echo", str(payload))
                build.return_value.open.assert_called_once()
                req = build.return_value.open.call_args.args[0]
                provider = json.loads(req.data)["provider"]
                self.assertFalse(provider["allow_fallbacks"])
                self.assertTrue(all(x == 0 for x in provider["max_price"].values()))
            finally:
                server.shutdown()
                thread.join()
                server.server_close()
