"""HALO handles approvals, Halodive handles Windows input. All effects are fake."""
import json
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import Mock, patch

import app
from desktop_control import DesktopControl


class HalodiveTests(unittest.TestCase):
    def setUp(self):
        self.bridge = DesktopControl(Path("fixture.exe"))
        self.bridge.native = Mock()
        self.bridge.launcher = Mock()
        self.bridge.launcher.destination.side_effect = lambda url: url
        self.bridge.Window = Mock()

    def test_preparation_has_no_effect_and_dispatch_is_once_only(self):
        b = self.bridge
        plan = b.handle({"prepare": ["open|notepad", "type|notepad|Hello World"]})
        b.launcher.app_launch.assert_not_called()
        b.target = Mock(return_value=Mock(Handle=12, Pid=2, App="notepad"))
        with patch.object(b.stop, "wait", return_value=False):
            result = b.handle({"run": plan["ticket"]})
        self.assertIn("Sent Windows actions", result["text"])
        b.launcher.app_launch.assert_called_once_with("notepad", True, None)
        b.Window.return_value.deliver.assert_called_once_with({"op":"type", "text":"Hello World"}, "Background")
        with self.assertRaises(ValueError):
            b.handle({"run": plan["ticket"]})

    def test_cancel_expiry_and_partial_failures(self):
        b = self.bridge
        ticket = b.handle({"prepare": ["open|chrome"]})["ticket"]
        b.handle({"discard": ticket})
        with self.assertRaises(ValueError):
            b.handle({"run":ticket})
        ticket = b.handle({"prepare": ["open|chrome"]})["ticket"]
        with patch("desktop_control.time.monotonic", return_value=10**15), self.assertRaises(ValueError):
            b.handle({"run":ticket})
        b.launcher.app_launch.assert_not_called()
        b.target = Mock(side_effect=ValueError("Target changed."))
        ticket = b.handle({"prepare": ["press|chrome|tab", "open|chrome"]})["ticket"]
        result = b.handle({"run": ticket})
        self.assertIn("Stopped at action 1", result["text"])
        b.launcher.app_launch.assert_not_called()

    def test_whole_plan_is_validated_before_any_app_launch(self):
        for bad in ["open|powershell", "type|chrome|script", "press|word|alt+f4", "type|notepad|hi\n",
                    "click|edge|", "browse|notepad|https://example.org", "browse|chrome|file:///secret"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.bridge.handle({"prepare": ["open|notepad", bad]})
        for bad in ([], {}, {"action":"start","key":"fixture"}, {"steps":["open|chrome"]},
                    {"prepare":["open|chrome"]*9}, {"run":"unknown"}):
            with self.assertRaises(ValueError):
                self.bridge.handle(bad)
        self.bridge.launcher.app_launch.assert_not_called()

    def test_recording_actions_are_explicit(self):
        b = self.bridge
        b.start = Mock()
        b.finish = Mock(return_value="hello")
        b.handle({"action": "start"})
        b.start.assert_called_once_with()
        self.assertEqual(b.handle({"action":"finish"}), {"text":"hello"})
        b.launcher.app_launch.assert_not_called()

    def test_desktop_only(self):
        with TemporaryDirectory() as tmp, patch.object(app, "DATA", Path(tmp)), \
                patch.object(app, "discover_local_model"), app.create_server(0) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            origin = f"http://127.0.0.1:{server.server_port}"
            server.halodive = self.bridge

            def post(body, source=origin):
                client = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                try:
                    client.request("POST", "/api/halodive", json.dumps(body),
                                   {"Origin": source, "Content-Type":"application/json"})
                    response = client.getresponse()
                    return response.status, json.loads(response.read())
                finally:
                    client.close()
            try:
                self.assertEqual(post({})[0], 404)
                server.desktop = True
                self.assertEqual(post({"action":"start"}, "https://example.org")[0], 403)
                self.assertEqual(post({"command":"open calculator"})[0], 400)
                self.assertEqual(post([])[0], 400)
                self.assertEqual(post({"prepare":["open|calculator"]})[0], 200)
                self.bridge.launcher.app_launch.assert_not_called()
            finally:
                server.shutdown()
