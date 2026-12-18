"""HALO handles approvals, Halodive handles Windows input. All effects are fake."""
import base64
import json
import providers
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
        self.bridge.snapshot = Mock(return_value="before")
        self.bridge.observe = Mock(return_value={"image":"after", "changed":True, "visible":"hello"})

    def test_preparation_has_no_effect_and_dispatch_is_once_only(self):
        b = self.bridge
        plan = b.handle({"prepare": ["open|notepad", "type|notepad|Hello World"]})
        b.launcher.app_launch.assert_not_called()
        b.target = Mock(return_value=Mock(Handle=12, Pid=2, App="notepad"))
        with patch.object(b.stop, "wait", return_value=False):
            result = b.handle({"run": plan["ticket"]})
        self.assertTrue(result["completed"])
        b.Window.return_value.deliver.assert_not_called()
        with self.assertRaises(ValueError):
            b.handle({"run": plan["ticket"]})
        final = b.handle({"run":result["next"]})
        self.assertIsNone(final["next"])
        self.assertEqual(final["observation"]["visible"], "hello")
        self.assertEqual(b.observe.call_count, 2)
        b.target.assert_called_once_with("notepad", True)
        b.launcher.app_launch.assert_called_once_with("notepad", True, None)
        b.Window.return_value.deliver.assert_called_once_with({"op":"type", "text":"Hello World"}, "Background")
        with self.assertRaises(ValueError):
            b.handle({"run": plan["ticket"]})

    def test_inspect_refresh_once_and_stop_between_apps(self):
        b = self.bridge
        b.target = Mock(return_value=Mock())
        plan = b.handle({"prepare":["inspect|chrome", "open|notepad"]})
        first = b.handle({"run":plan["ticket"]})
        with patch.object(b.stop, "wait", return_value=False):
            self.assertIn("observation", b.handle({"refresh":first["frame"]}))
        with self.assertRaises(ValueError):
            b.handle({"refresh":first["frame"]})
        b.handle({"action":"stop"})
        with self.assertRaises(ValueError):
            b.handle({"run":first["next"]})
        b.launcher.app_launch.assert_not_called()
        b.Window.assert_not_called()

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

    def test_window_image_only_sent_to_local_vision(self):
        frame = base64.b64encode(b"\xff\xd8\xfffixture\xff\xd9").decode()
        def send(provider, model):
            return providers.relay_stage(provider, model, "fixture", 80, progress=Mock(), desktop_frame=frame)
        with patch.object(providers, "_local_ollama_with_progress", return_value={"message":{"content":"{}"}}) as local:
            for provider, model in [("ollama","qwen3-vl:cloud"), ("ollama","qwen3:4b"), ("openrouter","qwen3-vl:2b")]:
                with self.assertRaises(ValueError):
                    send(provider, model)
            local.assert_not_called()
            send("ollama","qwen3-vl:2b")
            messages = local.call_args.args[0]["messages"]
            self.assertEqual([m["images"] for m in messages if "images" in m], [[frame]])
            self.assertEqual(messages[-1]["role"], "assistant")

    def test_named_cloud_vision_requires_consent_and_serializes_one_image(self):
        frame = base64.b64encode(b"\xff\xd8\xfffixture\xff\xd9").decode()
        def send(provider, model, **opts):
            return providers.relay_stage(provider, model, "fixture", 80, api_key="fixture-only",
                                         desktop_frame=frame, **opts)
        with patch.object(providers, "_relay_request", return_value={}) as upstream:
            for opts in ({}, {"desktop_cloud_consent":1}, {"desktop_cloud_consent":True, "strict_zero_cost":True}):
                with self.assertRaises(ValueError):
                    send("openai","gpt-4o-mini",**opts)
            for model in ("openrouter/free","openrouter/auto"):
                with self.assertRaises(ValueError):
                    send("openrouter",model,desktop_cloud_consent=True)
            upstream.assert_not_called()
            for provider,model in [("openai","gpt-4o-mini"),("anthropic","claude-sonnet-4-6"),
                                   ("gemini","gemini-2.5-flash"),("openrouter","openai/gpt-4o"),
                                   ("groq","meta-llama/llama-4-scout-17b-16e-instruct")]:
                send(provider,model,desktop_cloud_consent=True)
                body = upstream.call_args.args[3]
                self.assertEqual(json.dumps(body).count(frame),1)
                if provider == "gemini":
                    self.assertEqual(body["contents"][0]["parts"][1]["inlineData"]["data"],frame)
                elif provider == "anthropic":
                    self.assertEqual(body["messages"][0]["content"][0]["source"]["data"],frame)
                else:
                    self.assertEqual(body["messages"][-1]["content"][1]["image_url"]["url"],
                                     "data:image/jpeg;base64," + frame)
                if provider == "openrouter":
                    self.assertFalse(body["provider"]["allow_fallbacks"])

    def test_desktop_only(self):
        with TemporaryDirectory() as tmp, patch.object(app, "DATA", Path(tmp)), \
                patch.object(app, "discover_local_model"), app.create_server(0) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            origin = f"http://127.0.0.1:{server.server_port}"
            server.halodive = self.bridge

            def post(body, source=origin, path="/api/halodive", **headers):
                client = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                try:
                    client.request("POST", path, json.dumps(body),
                                   {"Origin": source, "Content-Type":"application/json", **headers})
                    response = client.getresponse()
                    return response.status, json.loads(response.read())
                finally:
                    client.close()
            try:
                frame = dict(provider="openai", model="gpt-4o-mini", stage="solve", desktop_frame="fixture")
                headers = {"X-HALO-Window":"1","Accept":"application/json"}
                self.assertEqual(post(frame, path="/api/relay", **headers)[0],403)
                self.assertEqual(post({})[0], 404)
                server.desktop = True
                self.assertEqual(post(frame, path="/api/relay", **headers)[0],403)
                frame["desktop_cloud_consent"] = True
                self.assertEqual(post(frame, "https://example.org", "/api/relay", **headers)[0],403)
                self.assertEqual(post(frame, path="/api/relay")[0],403)
                self.assertEqual(post({"action":"start"}, "https://example.org")[0], 403)
                self.assertEqual(post({"command":"open calculator"})[0], 400)
                self.assertEqual(post([])[0], 400)
                self.assertEqual(post({"prepare":["open|calculator"]})[0], 200)
                self.bridge.launcher.app_launch.assert_not_called()
            finally:
                server.shutdown()
