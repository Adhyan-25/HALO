"""The local bridge never accepts a Windows command from a caller."""
import json
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import Mock, patch

import app
import desktop


class HalodiveTests(unittest.TestCase):
    def test_native_picker(self):
        with TemporaryDirectory() as tmp, patch.object(desktop, "APP_DIRECTORY", Path(tmp)), \
                patch.object(desktop, "HALODIVE", Path(tmp) / "Halodive.exe"), \
                patch.object(desktop.subprocess, "run") as run, patch.object(desktop.subprocess, "Popen") as launch:
            desktop.HALODIVE.write_bytes(b"fixture")
            run.return_value = Mock(returncode=0, stdout="  Hello HALO  ".encode())
            self.assertEqual(desktop.open_halodive(), "Hello HALO")
            binary, mode = run.call_args.args[0]
            self.assertEqual(mode, "--halo")
            self.assertEqual(Path(binary).read_bytes(), b"fixture")
            launch.assert_not_called()
            run.return_value = Mock(returncode=2)
            self.assertEqual(desktop.open_halodive(), "")
            self.assertEqual(launch.call_args.args[0], [binary])
            run.return_value = Mock(returncode=1)
            with self.assertRaises(OSError):
                desktop.open_halodive()
            self.assertEqual(launch.call_count, 1)

    def test_desktop_only(self):
        with TemporaryDirectory() as tmp, patch.object(app, "DATA", Path(tmp)), \
                patch.object(app, "discover_local_model"), app.create_server(0) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            origin = f"http://127.0.0.1:{server.server_port}"
            server.halodive = Mock(return_value="test")

            def post(body, source=origin):
                client = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                try:
                    client.request("POST", "/api/halodive", json.dumps(body),
                                   {"Origin": source, "Content-Type": "application/json"})
                    response = client.getresponse()
                    return response.status, json.loads(response.read())
                finally:
                    client.close()

            try:
                self.assertEqual(post({})[0], 404)
                server.desktop = True
                self.assertEqual(post({}, "https://example.org")[0], 403)
                self.assertEqual(post({"command": "open calculator"})[0], 400)
                self.assertEqual(post([])[0], 400)
                self.assertEqual(post({}), (200, {"text": "test"}))
                server.halodive.assert_called_once_with()
            finally:
                server.shutdown()
