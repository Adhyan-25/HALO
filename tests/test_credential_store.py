import unittest
import json
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from credential_store import CredentialStore, CredentialStoreUnavailable
import app


class FakeBackend:
    available = True

    def __init__(self):
        self.values = {}

    def read(self, target):
        return self.values.get(target)

    def write(self, target, value):
        self.values[target] = value

    def delete(self, target):
        self.values.pop(target, None)


class CredentialStoreTests(unittest.TestCase):
    def test_provider_keys_use_only_allowlisted_credential_manager_targets(self):
        backend = FakeBackend()
        store = CredentialStore(backend=backend)
        store.set("openrouter", "fake-provider-key-1234")
        self.assertEqual(store.get("openrouter"), "fake-provider-key-1234")
        self.assertEqual(store.list(), {"openrouter": "fake-provider-key-1234"})
        with self.assertRaises(ValueError):
            store.set("unknown", "fake-provider-key")
        self.assertEqual(set(backend.values), {"HALO/provider/openrouter"})
        store.delete("openrouter")
        self.assertEqual(store.list(), {})

    def test_unavailable_native_store_fails_closed_without_plaintext_fallback(self):
        backend = type("Unavailable", (), {"available": False})()
        store = CredentialStore(backend=backend)
        with self.assertRaises(CredentialStoreUnavailable):
            store.set("openai", "fake-key")
        with self.assertRaises(CredentialStoreUnavailable):
            store.get("openai")
        self.assertFalse(hasattr(store, "fallback"))

    def test_local_credential_route_is_origin_checked_and_uses_native_store(self):
        backend = FakeBackend()
        store = CredentialStore(backend=backend)
        with tempfile.TemporaryDirectory() as temporary, patch.object(app, "DATA", Path(temporary)), patch.object(app, "CREDENTIAL_STORE", store):
            server = app.create_server(0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                request = urllib.request.Request(base + "/api/provider-credentials", method="POST",
                    headers={"Origin": base, "Content-Type": "application/json"},
                    data=json.dumps({"provider": "openrouter", "api_key": "fake-provider-key-1234"}).encode())
                with urllib.request.urlopen(request, timeout=3) as response:
                    self.assertEqual(json.load(response), {"saved": True})
                with urllib.request.urlopen(base + "/api/provider-credentials", timeout=3) as response:
                    self.assertEqual(json.load(response), {"available": True, "keys": {"openrouter": "fake-provider-key-1234"}})
                malicious = urllib.request.Request(base + "/api/provider-credentials", method="POST",
                    headers={"Origin": "http://evil.invalid", "Content-Type": "application/json"},
                    data=json.dumps({"provider": "openrouter", "api_key": "fake-other-key-9999"}).encode())
                with self.assertRaises(urllib.error.HTTPError) as denied:
                    urllib.request.urlopen(malicious, timeout=3)
                self.assertEqual(denied.exception.code, 403)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
