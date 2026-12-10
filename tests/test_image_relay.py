import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

import app
import providers

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aUloAAAAASUVORK5CYII="
IMAGE = {"mime_type": "image/png", "data": PNG}


class ImageRelayTests(unittest.TestCase):
    def setUp(self):
        storage = tempfile.TemporaryDirectory()
        self.addCleanup(storage.cleanup)
        data = patch.object(app, "DATA", Path(storage.name))
        data.start()
        self.addCleanup(data.stop)
        self.server = app.create_server(0)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.body = {"provider": "gemini", "model": "gemini-2.5-flash-lite", "prompt": "fixture question",
                     "stage": "solve", "api_key": "fixture", "image": IMAGE, "image_cloud_consent": True}

    def send(self, update=None, *, marker=True, origin=None):
        headers = {"Content-Type": "application/json", "Origin": origin or self.origin,
                   "Sec-Fetch-Site": "same-origin"}
        if marker:
            headers["X-HALO-Image"] = "1"
        req = urllib.request.Request(self.origin + "/api/relay",
                                     data=json.dumps({**self.body, **(update or {})}).encode(), headers=headers)
        return urllib.request.urlopen(req, timeout=4)

    def test_text_and_inline_image_share_one_fixed_provider_call_and_never_persist(self):
        response = {"candidates": [{"content": {"parts": [{"text": '{"answer":"a pixel"}'}]}}]}
        with patch.object(providers, "_relay_request", return_value=response) as upstream:
            with self.send() as reply:
                self.assertEqual(json.load(reply)["text"], '{"answer":"a pixel"}')
            upstream.assert_called_once()
            provider, url, _, payload, model = upstream.call_args.args
            self.assertEqual(provider, "gemini")
            self.assertEqual(url, "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent")
            self.assertEqual(model, "gemini-2.5-flash-lite")
            self.assertEqual(payload["contents"][0]["parts"], [
                {"text": "fixture question"}, {"inlineData": {"mimeType": "image/png", "data": PNG}},
            ])
        self.assertEqual(app.recent(), [])

    def test_wrong_image_mime_origin_route_or_consent_never_forward(self):
        with patch.object(providers, "_relay_request") as upstream:
            for invalid in ({"model": "gemini-2.5-pro"}, {"provider": "ollama"},
                            {"image_cloud_consent": False}, {"strict_zero_cost": True}, {"stage": "plan"},
                            {"image":{"mime_type":"image/webp","data":PNG}}, {"prior_turns": []}):
                with self.subTest(invalid=invalid), self.assertRaises(urllib.error.HTTPError) as error:
                    self.send(invalid)
                self.assertEqual(error.exception.code, 400)
            for options, code in (({"origin":"https://example.invalid"},403),({"marker":False},400)):
                with self.assertRaises(urllib.error.HTTPError) as error:
                    self.send(**options)
                self.assertEqual(error.exception.code, code)
            upstream.assert_not_called()
