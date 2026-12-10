import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import app


class AccountEntryTests(unittest.TestCase):
    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        storage = contexts.enter_context(tempfile.TemporaryDirectory())
        contexts.enter_context(patch.object(app, "DATA", Path(storage)))
        contexts.enter_context(patch.object(app, "discover_local_model"))
        self.server = app.create_server(0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.origin = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def get(self, path):
        return urllib.request.urlopen(self.origin + path, timeout=4)

    def post(self, payload, origin):
        headers = {"Content-Type": "application/json"}
        if origin:
            headers["Origin"] = origin
        request = urllib.request.Request(self.origin + "/api/account", json.dumps(payload).encode(), headers)
        return urllib.request.urlopen(request, timeout=4)

    def test_guest_workbench_and_account_page_work_without_auth_config(self):
        with patch.dict("os.environ", {"HALO_ACCOUNT_ORIGIN": ""}):
            with self.get("/workbench") as response:
                self.assertIn(b'href="/account"', response.read())
            with self.get("/account") as response:
                self.assertIn(b"Continue to Workbench", response.read())
                self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
            with self.get("/api/account") as response:
                self.assertEqual(json.load(response), {"state": "unavailable"})
            with self.get("/api/state") as response:
                self.assertEqual(json.load(response)["runs"], [])

    def test_desktop_uses_the_official_account_page_without_an_environment_variable(self):
        with patch.dict(os.environ), patch.object(app.webbrowser, "open", return_value=True) as open_browser:
            os.environ.pop("HALO_ACCOUNT_ORIGIN", None)
            with self.get("/api/account") as response:
                self.assertEqual(json.load(response), {"state": "unavailable"})
            self.server.desktop = True
            with self.get("/api/account") as response:
                self.assertEqual(json.load(response), {"state": "external"})
            open_browser.assert_not_called()
            with self.post({"action": "open"}, self.origin) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("does not sign in this app", json.load(response)["message"])
            open_browser.assert_called_once_with("https://halo-adhyan-25.vercel.app/account", new=2)

    def test_desktop_owner_can_disable_browser_sign_in(self):
        self.server.desktop = True
        with patch.dict(os.environ, {"HALO_ACCOUNT_ORIGIN": ""}):
            with self.get("/api/account") as response:
                self.assertEqual(json.load(response), {"state": "unavailable"})

    def test_desktop_opens_only_the_configured_https_account_page(self):
        with patch.dict("os.environ", {"HALO_ACCOUNT_ORIGIN": "https://halo.example"}), patch.object(
            app.webbrowser, "open", return_value=True
        ) as open_browser:
            with self.get("/api/account") as response:
                self.assertEqual(json.load(response), {"state": "external"})
            for origin in (None, "https://elsewhere.example"):
                with self.assertRaises(urllib.error.HTTPError) as error:
                    self.post({"action": "open"}, origin)
                self.assertEqual(error.exception.code, 403)
            with self.assertRaises(urllib.error.HTTPError) as error:
                self.post({"action": "open", "url": "https://elsewhere.example"}, self.origin)
            self.assertEqual(error.exception.code, 400)
            open_browser.assert_not_called()
            with self.post({"action": "open"}, self.origin) as response:
                self.assertEqual(response.status, 200)
            open_browser.assert_called_once_with("https://halo.example/account", new=2)

    def test_desktop_refuses_unsafe_account_origins(self):
        for origin in ("http://halo.example", "https://halo.example@bad.example", "https://halo.example/#another",
                       "https://halo.example/elsewhere", "https://halo.example\\bad.example"):
            with self.subTest(origin=origin), patch.dict("os.environ", {"HALO_ACCOUNT_ORIGIN": origin}):
                self.assertIsNone(app.hosted_account_url())
