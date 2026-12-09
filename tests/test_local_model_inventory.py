import http.client
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import app
import local_models


class InventoryTests(unittest.TestCase):
    def test_only_bounded_observed_fields_and_valid_artifact_identifiers(self):
        digest = "a" * 64
        result = local_models.parse_inventory({"models": [
            {"name": "community/a:7b", "digest": digest, "size": 123456,
             "license": "injected", "publisher": "unverified"},
            {"model": "cloud/remote:latest", "size": -1, "remote_host": "https://example.invalid"},
            {"name": "community/a:7b", "digest": digest},
            {"name": "bad\nname", "digest": digest}, {"name": "other", "size": True, "digest": "bad"},
            None,
        ]})
        self.assertEqual(result, {"models": [
            {"name": "community/a:7b", "digest": digest, "size_bytes": 123456, "cloud_hint": False},
            {"name": "cloud/remote:latest", "digest": None, "size_bytes": None, "cloud_hint": True},
            {"name": "other", "digest": None, "size_bytes": None, "cloud_hint": False},
        ], "truncated": False})

    def test_two_different_digests_for_same_name_are_ambiguous(self):
        result = local_models.parse_inventory({"models": [
            {"name": "community/a:7b", "digest": "a" * 64},
            {"name": "community/a:7b", "digest": "b" * 64},
        ]})
        self.assertIsNone(result["models"][0]["digest"])

    def test_invalid_or_oversized_response_is_unavailable(self):
        for response in (b'{"models":{}}', b"x" * (1024 * 1024 + 1)):
            with self.subTest(length=len(response)):
                opener = unittest.mock.MagicMock()
                opener.open.return_value = io.BytesIO(response)
                with patch.object(local_models.urllib.request, "build_opener", return_value=opener):
                    self.assertEqual(local_models.installed_inventory()["state"], "unavailable")
                self.assertEqual(opener.open.call_args.args, (local_models.OLLAMA + "/api/tags",))

    def test_desktop_only_and_no_cross_origin(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(app, "DATA", Path(tmp)), patch.object(app, "discover_local_model"):
                server = app.create_server(0)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                with patch.object(local_models, "installed_inventory", return_value={"state": "ready", "models": []}) as inventory:
                    self.assertEqual(self.request(server)[0], 404)
                    server.desktop = True
                    self.assertEqual(self.request(server, {"Origin": "https://outside.example"})[0], 403)
                    inventory.assert_not_called()
                    self.assertEqual(self.request(server), (200, {"state": "ready", "models": []}))
                    inventory.assert_called_once_with()
            finally:
                server.shutdown()
                worker.join()
                server.server_close()

    @staticmethod
    def request(server, headers=None):
        client = http.client.HTTPConnection("127.0.0.1", server.server_port)
        try:
            client.request("GET", "/api/local-model-inventory", headers=headers or {})
            response = client.getresponse()
            return response.status, json.loads(response.read())
        finally:
            client.close()
