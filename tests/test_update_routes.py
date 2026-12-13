import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import app


class UpdateRouteTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        with patch.object(app, 'DATA', Path(self.folder.name)), patch.object(app, 'discover_local_model'):
            self.server = app.create_server(0)
        self.manager = Mock()
        self.manager.snapshot.return_value = {'state': 'up_to_date', 'current_version': '0.3.0'}
        self.manager.check.return_value = {'state': 'checking'}
        self.server.updater = self.manager
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()

    def tearDown(self):
        self.server.shutdown()
        self.worker.join()
        self.server.server_close()
        self.folder.cleanup()

    def request(self, method, path, origin=None):
        client = http.client.HTTPConnection('127.0.0.1', self.server.server_port)
        headers = {'Content-Type': 'application/json'}
        if origin:
            headers['Origin'] = origin
        client.request(method, path, body='{}' if method == 'POST' else None, headers=headers)
        response = client.getresponse()
        result = response.status, json.loads(response.read())
        client.close()
        return result

    def test_update_button_and_assets_on_desktop_pages_only(self):
        def get_page(path):
            client = http.client.HTTPConnection('127.0.0.1', self.server.server_port)
            try:
                client.request('GET', path)
                response = client.getresponse()
                self.assertEqual(response.status, 200)
                return response.read()
            finally:
                client.close()

        marker = b'data-public-desktop-updates'
        script = b'<script defer src="/desktop-updates.js"></script>'
        for path in ('/', '/guide', '/why-halo', '/account', '/admin',
                     '/effort.html', '/harness.html', '/plan-comparison.html'):
            with self.subTest(path=path):
                self.server.desktop = False
                content = get_page(path)
                self.assertNotIn(marker, content)
                self.assertNotIn(script, content)
                self.server.desktop = True
                content = get_page(path)
                self.assertEqual(content.count(marker), 1)
                self.assertEqual(content.count(script), 1)
                self.assertIn(b'aria-controls="desktop-updates-dialog">Update</button>', content)
                self.assertNotIn(b'href="/workbench#updates"', content)
        content = get_page('/workbench')
        self.assertNotIn(marker, content)
        self.assertEqual(content.count(script), 1)

    def test_reports_current_status(self):
        code, payload = self.request('GET', '/api/updates')
        self.assertEqual(code, 200)
        self.assertEqual(payload['state'], 'up_to_date')

    def test_explicit_post_starts_check(self):
        self.assertEqual(self.request('POST', '/api/updates/check')[0], 200)
        self.manager.check.assert_called_once()

    def test_external_origin_cannot_trigger_install(self):
        self.assertEqual(self.request('POST', '/api/updates/install', 'https://evil.example')[0], 403)
        self.manager.install.assert_not_called()

    def test_updates_not_exposed_without_desktop_manager(self):
        self.server.updater = None
        self.assertEqual(self.request('POST', '/api/updates/install')[0], 404)

    def test_two_related_solves_hold_desktop_lock_until_both_finish(self):
        group = "12345678-1234-4567-8901-23456789abcd"

        def post(provider, stage="solve", token=group):
            headers = {"Content-Type": "application/json"}
            if token:
                headers["X-HALO-Parallel"] = token
            client = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
            try:
                body = json.dumps({"provider": provider, "model": "fixture", "stage": stage, "prompt": "Test"})
                client.request("POST", "/api/relay", body=body, headers=headers)
                response = client.getresponse()
                response.read()
                return response.status
            finally:
                client.close()

        started, finish = threading.Event(), threading.Event()
        statuses = []

        def relay(provider, *args, **kwargs):
            if provider == "ollama":
                started.set()
                finish.wait(5)
            return {"text": "fixture"}

        with patch.object(app, "relay_stage", side_effect=relay) as send:
            worker = threading.Thread(target=lambda: statuses.append(post("ollama")))
            worker.start()
            try:
                self.assertTrue(started.wait(3))
                self.assertEqual(post("gemini", token=None), 409)
                self.assertEqual(post("gemini", token="a"+group[1:]), 409)
                self.assertEqual(post("gemini", stage="reply"), 400)
                self.assertEqual(post("ollama"), 409)
                self.assertEqual(post("magnitude"), 409)
                self.assertEqual(post("gemini"), 200)
                self.assertTrue(app.RUN_LOCK.locked())
                self.assertEqual(self.request("POST", "/api/updates/install")[0], 409)
                self.assertEqual(send.call_count, 2)
            finally:
                finish.set()
                worker.join(6)
            self.assertEqual(statuses, [200])
            self.assertFalse(app.RUN_LOCK.locked())
            with app.RUN_LOCK:
                self.assertEqual(post("gemini"), 409)

    def test_provider_relay_is_paused_during_updates(self):
        self.manager.snapshot.return_value = {'state': 'downloading'}
        self.assertEqual(self.request('POST', '/api/relay')[0], 409)


if __name__ == '__main__':
    unittest.main()
