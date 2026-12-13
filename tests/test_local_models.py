import http.client
import io
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
import urllib.error
from unittest.mock import MagicMock, patch

import app
import local_models


def stream(*events):
    connection = MagicMock()
    body = io.BytesIO(b"".join(json.dumps(e).encode() + b"\n" for e in events))
    response = connection.getresponse.return_value.__enter__.return_value
    response.status = 200
    response.readline.side_effect = body.readline
    return connection


def wait(manager):
    deadline = time.time() + 5
    while manager.snapshot()["state"] in ("pulling", "canceling") and time.time() < deadline:
        time.sleep(0.01)
    return manager.snapshot()


class HardwareTests(unittest.TestCase):
    def test_dxgi_preserves_64_bit_dedicated_vram_and_ignores_software(self):
        desc = local_models._AdapterDesc(description="Example GPU", dedicated_video=12 * 1024**3,
                                        shared_system=16 * 1024**3)
        self.assertEqual(local_models._adapter_memory(desc),
                         {"name": "Example GPU", "memory_type": "dedicated", "vram_gb": 12})
        desc.flags = 2
        self.assertIsNone(local_models._adapter_memory(desc))
        desc.flags = 0
        desc.dedicated_video = 0
        self.assertEqual(local_models._adapter_memory(desc),
                         {"name": "Example GPU", "memory_type": "shared", "vram_gb": None})
        desc.shared_system = 0
        self.assertEqual(local_models._adapter_memory(desc)["memory_type"], "unknown")

    @unittest.skipUnless(os.name == "nt", "Windows desktop hardware providers")
    def test_windows_native_scan_has_safe_shape(self):
        # Run the real Windows entry point in CI without logging any host readings.
        report = local_models.hardware()
        self.assertEqual(set(report), {"cpu", "ram_gb", "gpu"})
        gpu = report["gpu"]
        if gpu is not None:
            self.assertEqual(set(gpu), {"name", "vram_gb", "memory_type"})
            self.assertIn(gpu["memory_type"], {"dedicated", "shared", "unknown"})
        if local_models.ctypes.sizeof(local_models.ctypes.c_void_p) == 8:
            self.assertEqual(local_models.ctypes.sizeof(local_models._AdapterDesc), 312)

    def test_windows_scan_selects_largest_dedicated_adapter(self):
        adapters = [{"name": "Integrated", "memory_type": "shared", "vram_gb": None},
                    {"name": "Discrete", "memory_type": "dedicated", "vram_gb": 12}]
        with patch.object(local_models.os, "name", "nt"), patch.object(local_models, "_ram_gb", return_value=15.8), \
             patch.object(local_models, "_cpu_name", return_value="Example CPU"), \
             patch.object(local_models, "_dxgi_adapters", return_value=adapters):
            self.assertEqual(local_models.hardware(), {"cpu": "Example CPU", "ram_gb": 15.8, "gpu": adapters[1]})

    def test_non_windows_scan_does_not_read_hardware(self):
        with patch.object(local_models.os, "name", "posix"), patch.object(local_models, "_ram_gb") as read:
            self.assertEqual(local_models.hardware(), {"cpu": None, "ram_gb": None, "gpu": None})
            read.assert_not_called()


class SuggestTests(unittest.TestCase):
    def test_largest_model_that_fits_the_gpu(self):
        result = local_models.suggest({"ram_gb": 16, "gpu": {"name": "RTX", "vram_gb": 8, "memory_type": "dedicated"}}, [])
        self.assertEqual(result["recommended"], "qwen2.5:7b")
        self.assertIn("GPU", result["reason"])

    def test_cpu_only_uses_ram(self):
        result = local_models.suggest({"ram_gb": 8, "gpu": None}, [])
        self.assertEqual(result["recommended"], "qwen2.5:3b")
        self.assertEqual({o["model"]: o["runs_on"] for o in result["options"]}["qwen2.5:7b"], None)

    def test_cpu_is_capped_for_speed_even_with_lots_of_ram(self):
        result = local_models.suggest({"ram_gb": 32, "gpu": None}, [])
        self.assertEqual(result["recommended"], "qwen2.5:3b")
        self.assertTrue(all(o["fits"] for o in result["options"]))

    def test_unknown_or_low_memory_does_not_promise_a_fit(self):
        self.assertIsNone(local_models.suggest({"ram_gb": 2, "gpu": None}, [])["recommended"])
        unknown = local_models.suggest({"ram_gb": None, "gpu": None}, [])
        self.assertIsNone(unknown["recommended"])
        self.assertTrue(all(option["fit_status"] == "unknown" for option in unknown["options"]))

    def test_shared_gpu_is_not_added_to_system_ram(self):
        result = local_models.suggest(
            {"ram_gb": 4, "gpu": {"vram_gb": 16, "memory_type": "shared"}}, []
        )
        self.assertIsNone(result["recommended"])
        self.assertTrue(all(option["runs_on"] != "gpu" for option in result["options"]))
        self.assertIn("not counted", result["assumptions"]["memory_notes"][0])

    def test_unclassified_gpu_memory_is_not_treated_as_dedicated(self):
        for gpu in ({"vram_gb": 16}, {"vram_gb": 16, "memory_type": "unknown"}):
            with self.subTest(gpu=gpu):
                report = local_models.suggest({"ram_gb": 4, "gpu": gpu}, [])
                self.assertIsNone(report["recommended"])
                self.assertIsNone(report["assumptions"]["dedicated_vram_gib"])

    def test_larger_context_increases_required_memory_and_can_change_fit(self):
        hw = {"ram_gb": None, "gpu": {"vram_gb": 4, "memory_type": "dedicated"}}
        small = local_models.suggest(hw, [], context_tokens=2048)
        large = local_models.suggest(hw, [], context_tokens=16384)
        self.assertEqual(small["recommended"], "qwen2.5:3b")
        self.assertEqual(large["recommended"], "qwen2.5:1.5b")
        self.assertGreater(large["options"][0]["estimated_gpu_gib"], small["options"][0]["estimated_gpu_gib"])

    def test_rejects_non_integer_or_unbounded_context(self):
        for bad in (True, 0, 1400.5, 32000, "4096"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                local_models.suggest({}, [], context_tokens=bad)

    def test_marks_installed_models(self):
        options = local_models.suggest({"ram_gb": 32, "gpu": None}, ["qwen2.5:3b"])["options"]
        self.assertEqual([o["model"] for o in options if o["installed"]], ["qwen2.5:3b"])


class StatusTests(unittest.TestCase):
    def test_not_running(self):
        with patch.object(local_models.urllib.request, "urlopen", side_effect=urllib.error.URLError("refused")):
            status = local_models.ollama_status()
        self.assertFalse(status["running"])
        self.assertEqual(status["download_url"], local_models.OLLAMA_DOWNLOAD_URL)

    def test_lists_installed_models(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"models": [{"name": "qwen2.5:3b", "size": 1_900_000_000}]}).encode()
        with patch.object(local_models.urllib.request, "urlopen", return_value=response):
            status = local_models.ollama_status()
        self.assertTrue(status["running"])
        self.assertEqual(status["models"], [{"model": "qwen2.5:3b", "size_gb": 1.9}])


class PullTests(unittest.TestCase):
    def test_success_reports_progress_and_rediscovers(self):
        done = MagicMock()
        manager = local_models.PullManager(on_done=done)
        events = stream({"status": "pulling manifest"}, {"status": "downloading", "total": 100, "completed": 40},
                        {"status": "success"})
        with patch.object(local_models.http.client, "HTTPConnection", return_value=events):
            manager.start("qwen2.5:3b")
            state = wait(manager)
        self.assertEqual((state["state"], state["completed"], state["total"]), ("done", 40, 100))
        done.assert_called_once()

    def test_ollama_error_is_reported(self):
        manager = local_models.PullManager()
        with patch.object(local_models.http.client, "HTTPConnection", return_value=stream({"error": "disk full"})):
            manager.start("qwen2.5:3b")
            state = wait(manager)
        self.assertEqual((state["state"], state["error"]), ("error", "Not enough disk space."))

    def test_ollama_not_running(self):
        manager = local_models.PullManager()
        connection = MagicMock()
        connection.connect.side_effect = ConnectionRefusedError
        with patch.object(local_models.http.client, "HTTPConnection", return_value=connection):
            manager.start("qwen2.5:3b")
            state = wait(manager)
        self.assertIn("isn’t responding", state["error"])

    def test_cancel_closes_the_active_stream_and_never_claims_ready(self):
        manager = local_models.PullManager(on_done=MagicMock())
        started, unblocked = threading.Event(), threading.Event()
        connection = stream()
        def wait_for_cancel(_):
            started.set()
            self.assertTrue(unblocked.wait(2))
            return b""
        connection.getresponse.return_value.__enter__.return_value.readline.side_effect = wait_for_cancel
        connection.sock.shutdown.side_effect = lambda _: unblocked.set()
        with patch.object(local_models.http.client, "HTTPConnection", return_value=connection):
            manager.start("qwen2.5:3b")
            self.assertTrue(started.wait(1))
            self.assertEqual(manager.cancel()["state"], "canceling")
            self.assertEqual(wait(manager)["state"], "canceled")
        manager.on_done.assert_not_called()

    def test_disk_gate_uses_estimate_and_headroom_before_starting(self):
        setup = {"running": True, "models": [], "free_bytes": 2_900_000_000 - 1}
        with patch.object(local_models, "desktop_setup", return_value=setup), patch.object(local_models.PULLS, "start") as pull:
            with self.assertRaisesRegex(ValueError, "enough free space"):
                local_models.start_desktop_pull("qwen2.5:3b")
            setup["free_bytes"] = None
            with self.assertRaisesRegex(ValueError, "could not check"):
                local_models.start_desktop_pull("qwen2.5:3b")
            pull.assert_not_called()
            setup["models"] = ["qwen2.5:3b"]
            self.assertEqual(local_models.start_desktop_pull("qwen2.5:3b")["state"], "done")
            pull.assert_not_called()
            setup.update(models=[], free_bytes=3_000_000_000)
            local_models.start_desktop_pull("qwen2.5:3b")
            pull.assert_called_once_with("qwen2.5:3b")

    def test_ollama_is_reused_and_never_started_by_discovery(self):
        with patch.object(local_models, "installed_inventory", return_value={"state": "ready", "models": []}), \
                patch.object(local_models.subprocess, "Popen") as launch:
            self.assertTrue(local_models.desktop_setup()["running"])
            self.assertTrue(local_models.start_desktop_ollama()["running"])
            launch.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows desktop launcher")
    def test_ollama_start_uses_only_known_program_and_local_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "Programs/Ollama/ollama.exe"
            exe.parent.mkdir(parents=True)
            exe.touch()
            with patch.dict(os.environ, LOCALAPPDATA=temp, GEMINI_API_KEY="fixture"), \
                    patch.object(local_models, "installed_inventory", side_effect=[{"state": "unavailable"}, {"state": "ready"}]), \
                    patch.object(local_models.subprocess, "Popen") as launch:
                self.assertTrue(local_models.start_desktop_ollama()["running"])
                args, kwargs = launch.call_args
                self.assertEqual(args[0], [str(exe), "serve"])
                self.assertNotIn("GEMINI_API_KEY", kwargs["env"])
                self.assertEqual(kwargs["env"]["OLLAMA_HOST"], "127.0.0.1:11434")
                self.assertEqual(kwargs["env"]["OLLAMA_NO_CLOUD"], "1")

    def test_only_catalog_models(self):
        with self.assertRaises(ValueError):
            local_models.PullManager().start("../../evil")


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        with patch.object(app, "DATA", Path(self.folder.name)), patch.object(app, "discover_local_model"):
            self.server = app.create_server(0)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()

    def tearDown(self):
        self.server.shutdown()
        self.worker.join()
        self.server.server_close()
        self.folder.cleanup()

    def request(self, method, path, body=None, origin=None, setup=False):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        headers = {"Content-Type": "application/json", **({"Origin": origin} if origin else {})}
        if setup:
            headers["X-HALO-Setup"] = "1"
        client.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        response = client.getresponse()
        result = response.status, json.loads(response.read())
        client.close()
        return result

    def test_overview(self):
        with patch.object(local_models, "overview", return_value={"suggestion": {"recommended": "qwen2.5:3b"}}):
            code, payload = self.request("GET", "/api/local-models")
        self.assertEqual((code, payload["suggestion"]["recommended"]), (200, "qwen2.5:3b"))

    def test_scan_is_desktop_only_and_requires_same_origin(self):
        path = "/api/desktop-hardware"
        origin = f"http://127.0.0.1:{self.server.server_port}"
        with patch.object(local_models, "hardware", return_value={"cpu": "Test CPU"}) as scan:
            self.assertEqual(self.request("POST", path, origin=origin)[0], 404)
            self.server.desktop = True
            self.assertEqual(self.request("GET", path)[0], 404)
            self.assertEqual(self.request("POST", path)[0], 403)
            self.assertEqual(self.request("POST", path, origin="https://elsewhere.example")[0], 403)
            scan.assert_not_called()
            self.assertEqual(self.request("POST", path, origin=origin), (200, {"hardware": {"cpu": "Test CPU"}}))
            scan.assert_called_once_with()

    def test_legacy_overview_never_scans_hardware(self):
        with patch.object(local_models, "hardware") as scan, patch.object(
            local_models, "ollama_status", return_value={"models": []}
        ):
            code, data = self.request("GET", "/api/local-models")
            self.assertEqual((code, data["hardware"]), (200, {"cpu": None, "ram_gb": None, "gpu": None}))
            scan.assert_not_called()

    def desktop_pull(self, data, path="/api/local-models/pull"):
        self.server.desktop = True
        return self.request("POST", path, data, origin=f"http://127.0.0.1:{self.server.server_port}")

    def test_pull_blocked_on_standalone_and_for_unverified_origin(self):
        path = "/api/local-models/pull"
        with patch.object(local_models, "start_desktop_pull") as start:
            self.assertEqual(self.request("POST", path, {"model": "qwen2.5:3b"})[0], 404)
            self.server.desktop = True
            self.assertEqual(self.request("POST", path, {"model": "qwen2.5:3b"})[0], 403)
            start.assert_not_called()

    def test_start_requires_same_origin_desktop_action(self):
        path = "/api/local-models/start"
        origin = f"http://127.0.0.1:{self.server.server_port}"
        with patch.object(local_models, "start_desktop_ollama", return_value={"running": True}) as start:
            self.assertEqual(self.request("POST", path, {}, origin, True)[0], 404)
            self.server.desktop = True
            self.assertEqual(self.request("POST", path, {}, "https://example.org", True)[0], 403)
            self.assertEqual(self.request("POST", path, {}, origin)[0], 400)
            self.assertEqual(self.request("POST", path, {"path": "fixture"}, origin, True)[0], 400)
            self.assertEqual(self.request("POST", path, {}, origin, True)[0], 200)
            start.assert_called_once_with()

    def test_cancel_only_affects_halo_manager(self):
        with patch.object(local_models.PULLS, "cancel", return_value={"state": "canceling"}) as cancel:
            self.assertEqual(self.desktop_pull({}, "/api/local-models/cancel")[0], 200)
            cancel.assert_called_once_with()

    def test_pull_rejects_unknown_model(self):
        self.assertEqual(self.desktop_pull({"model": "x"})[0], 400)

    def test_pull_starts(self):
        with patch.object(local_models, "start_desktop_pull", return_value={"state": "pulling"}) as start:
            code, payload = self.desktop_pull({"model": "qwen2.5:3b"})
        self.assertEqual((code, payload["state"]), (200, "pulling"))
        start.assert_called_once_with("qwen2.5:3b")

    def test_external_origin_cannot_pull(self):
        with patch.object(local_models.PULLS, "start") as start:
            self.assertEqual(self.request("POST", "/api/local-models/pull", {"model": "qwen2.5:3b"},
                                          "https://evil.example")[0], 403)
        start.assert_not_called()


if __name__ == "__main__":
    unittest.main()
