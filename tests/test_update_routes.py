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

    def test_update_link_in_landing_and_guide_nav_only_on_desktop(self):
        def get_page(path):
            client = http.client.HTTPConnection('127.0.0.1', self.server.server_port)
            try:
                client.request('GET', path)
                response = client.getresponse()
                self.assertEqual(response.status, 200)
                return response.read()
            finally:
                client.close()

        link = b'href="/workbench#updates"'
        for path in ('/', '/guide', '/why-halo'):
            with self.subTest(path=path):
                self.server.desktop = False
                self.assertNotIn(link, get_page(path))
                self.server.desktop = True
                self.assertEqual(get_page(path).count(link), 1)
        self.assertNotIn(link, get_page('/workbench'))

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

    def test_provider_relay_is_paused_during_updates(self):
        self.manager.snapshot.return_value = {'state': 'downloading'}
        self.assertEqual(self.request('POST', '/api/relay')[0], 409)


if __name__ == '__main__':
    unittest.main()
