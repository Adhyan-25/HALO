"""The full local inventory endpoint may overlap independent engines, not cache either."""
from contextlib import contextmanager
import http.client
import json
import threading
import unittest
from unittest.mock import patch

import app
import providers


@contextmanager
def inventory_server():
    with app.LocalHTTPServer(("127.0.0.1", 0), app.Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def get_inventory(port, route="/api/models"):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", route)
        response = conn.getresponse()
        return response.status, json.load(response)
    finally:
        conn.close()


class InventoryRefreshTests(unittest.TestCase):
    def test_full_refresh_starts_both_engines_before_waiting_for_results(self):
        tags_started, gguf_started = threading.Event(), threading.Event()
        model = "fixture:latest"
        first_digest, second_digest = ("sha256:" + value * 64 for value in ("a", "b"))

        def tags():
            tags_started.set()
            # No artificial elapsed-speed assertion: require actual overlap.
            return {model: first_digest} if gguf_started.wait(1.0) else {}

        def gguf():
            gguf_started.set()
            return [{"id": "local:fixture", "context": 8192}] if tags_started.wait(1.0) else []

        with inventory_server() as port, patch.dict(providers.os.environ, OLLAMA_MODEL=""), patch.multiple(
            providers, _discovered_local_model="", _installed_local_models=[], _installed_local_versions={}
        ), patch.object(providers, "_ollama_tags", side_effect=tags) as read_tags, patch.object(
            app, "magnitude_models", side_effect=gguf
        ) as read_gguf:
            status, response = get_inventory(port)
            self.assertEqual(status, 200)
            self.assertEqual(response, {
                "local_model": model, "local_models": [model],
                "local_model_versions": {model: first_digest},
                "magnitude_models": [{"id": "local:fixture", "context": 8192}],
            })
            # Changed/removal state must refresh on the next GET: no cross-request cache.
            read_tags.side_effect = None
            read_tags.return_value = {model: second_digest, "undigested:latest": None}
            read_gguf.side_effect = None
            read_gguf.return_value = []
            _, changed = get_inventory(port)
            self.assertEqual(changed["local_models"], [model, "undigested:latest"])
            self.assertEqual(changed["local_model_versions"], {model: second_digest})
            self.assertEqual(changed["magnitude_models"], [])
            self.assertEqual(read_tags.call_count, 2)
            self.assertEqual(read_gguf.call_count, 2)

    def test_when_overlap_slots_busy_full_refresh_remains_complete(self):
        calls = []

        def tags():
            calls.append("ollama")
            return {}

        def gguf():
            calls.append("gguf")
            return [{"id": "local:fixture"}]

        with inventory_server() as port, patch.dict(providers.os.environ, OLLAMA_MODEL=""), patch.multiple(
            providers, _discovered_local_model="", _installed_local_models=[], _installed_local_versions={}
        ), patch.object(providers, "_ollama_tags", side_effect=tags), patch.object(app, "magnitude_models", side_effect=gguf), \
                patch.object(app, "_LOCAL_INVENTORY_OVERLAP", threading.BoundedSemaphore(0)):
            self.assertEqual(get_inventory(port), (200, {
                "local_model": "", "local_models": [], "local_model_versions": {},
                "magnitude_models": [{"id": "local:fixture"}],
            }))
            self.assertEqual(calls, ["ollama", "gguf"])
