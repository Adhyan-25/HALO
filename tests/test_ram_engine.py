import hashlib
import http.client
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import app
import providers
import ram_engine as ram


class EngineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.engine = ram.Engine(self.root, self.root, Mock())

    def test_private_startup_identity_and_integrity(self):
        def ready(**overrides):
            msg = dict(origin="http://127.0.0.1:54321", pid=92, apiVersion=2, nativeBuild=ram.BUILD)
            msg.update(overrides)
            return ram.ready_port(b"MAGNITUDE_ICN_READY " + json.dumps(msg).encode(), 92)
        self.assertEqual(ready(), 54321)
        for bad in [dict(origin="https://example.org:443"), dict(origin="http://127.0.0.1:0"),
                    dict(pid=93), dict(nativeBuild="other"), dict(apiVersion=3)]:
            with self.assertRaises(ValueError):
                ready(**bad)
        self.assertEqual(self.engine.control("status"), {"state": "portable"})
        exe = self.root / ram.EXE
        exe.parent.mkdir()
        exe.write_bytes(b"invalid")
        with patch("subprocess.Popen") as start, self.assertRaises(ValueError):
            self.engine.control("start")
        start.assert_not_called()

    def test_local_resident_fit_and_loaded_reuse(self):
        keys = ["local:small", "local:large", "local:disk", "local:remote"]
        files = [{"modelId": k, "files": [{}]} for k in keys[:3]]
        plans = []
        for key in keys:
            plan = {"_tag": "Fits", "residency": {"_tag": "Streamed" if key == keys[2] else "Resident"},
                    "memory": [{"memoryDomainId": "system", "requiredBytes": (8 if key == keys[1] else 2) * 2**30}]}
            plans.append({"subject": {"modelId": key}, "state": {"_tag": "Assessed", "profiles": [plan]}})
        loaded = []
        fixtures = {
            "/api/v1/local-models": {"models": files, "reconciliationComplete": True},
            "/api/v1/model-assessments": {"models": {"entries": plans}},
            "/api/v1/instances": {"instances": loaded},
            "/v1/models": {"data": [dict(object="model", owned_by="folder", id=k) for k in keys]},
        }
        self.engine.process = Mock()
        self.engine.request = Mock(side_effect=fixtures.__getitem__)
        with patch.object(ram, "engine", self.engine), patch.object(ram, "_ram_gb", return_value=4) as free:
            self.assertEqual([x["id"] for x in providers.magnitude_models()], [keys[0]])
            free.return_value = 1
            self.assertEqual(providers.magnitude_models(), [])
            loaded.append({"modelId": keys[0], "lifecycle": {"_tag": "Ready", "allocation": {
                "memoryDomains": [dict(memoryDomainId="system", modelBytes=2**30, contextBytes=2**30,
                                       computeBytes=0, auxiliaryBytes=0)]}}})
            self.assertEqual(providers.magnitude_models()[0]["ram"], 2)
            with self.assertRaises(providers.ProviderError):
                providers.relay_stage("magnitude", keys[1], "synthetic", 32)
            self.engine.request.side_effect = OSError
            with patch("http.client.HTTPConnection") as conn:
                self.assertEqual(providers.magnitude_models(), [])
                conn.assert_not_called()

    def test_gpu_memory_and_selection(self):
        plan = [dict(memoryDomainId="system", requiredBytes=2**30),
                dict(memoryDomainId="device-memory:fixture", requiredBytes=3*2**30, capacityBytes=4*2**30)]
        self.assertEqual(ram.memory_usage(plan, {}, 2), dict(ram=1, vram=3, loaded=False))
        self.assertIsNone(ram.memory_usage(plan, {}, 1))
        plan[1]["capacityBytes"] = 2**30
        self.assertIsNone(ram.memory_usage(plan, {}, 6))
        executor = dict(name="Fixture", id="gpu1", backend="vulkan", availability={"type": "available"})
        hw = dict(selected_executors=["gpu1"], physical_devices=[dict(kind="gpu", executors=[executor])])
        self.assertEqual(ram.accelerator_label(hw), "Fixture (VULKAN)")
        hw["selected_executors"] = ["host-cpu"]
        self.assertEqual(ram.accelerator_label(hw), "CPU")
        with patch.object(ram, "_dxgi_adapters", return_value=[dict(name="AMD Radeon"), dict(name="NVIDIA GTX")]):
            env = {}
            ram.prefer_discrete_vulkan(env)
            self.assertEqual(env, {"VK_LOADER_DRIVERS_SELECT": "*nv-vk64.json"})

    def test_starter_integrity_and_cancel(self):
        models = self.root / "models"
        models.mkdir()
        data = b"offline model fixture"
        with patch.object(ram, "STARTER_BYTES", len(data)), patch.object(ram, "STARTER_SHA", hashlib.sha256(data).hexdigest()), \
                patch("urllib.request.urlopen", side_effect=[io.BytesIO(data), io.BytesIO(b"x"*len(data)), io.BytesIO(data)]):
            self.engine.cancel.set()
            self.engine.download()
            self.assertFalse(list(models.iterdir()))
            self.engine.cancel.clear()
            self.engine.download()
            self.assertTrue(self.engine.download_error)
            self.assertFalse(list(models.iterdir()))
            self.engine.download()
            self.assertEqual((models / ram.STARTER).read_bytes(), data)

    def test_desktop_control_boundary(self):
        with app.LocalHTTPServer(("127.0.0.1", 0), app.Handler) as server:
            server.engine = Mock()
            server.engine.control.return_value = {"state": "off"}
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()

            def send(payload, origin=None):
                connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
                headers = {"Content-Type": "application/json", "X-HALO-Setup": "1",
                           "Origin": origin or f"http://127.0.0.1:{server.server_port}"}
                connection.request("POST", "/api/ram-engine", json.dumps(payload), headers)
                result = connection.getresponse()
                result.read()
                connection.close()
                return result.status
            try:
                action = {"action": "start"}
                self.assertEqual(send(action), 404)
                server.desktop = True
                self.assertEqual(send(action, "https://example.org"), 403)
                self.assertEqual(send(dict(action, path="arbitrary")), 400)
                self.assertEqual(send(dict(action="ssd", path="arbitrary")), 400)
                self.assertEqual(send(dict(action="ssd", model=["bad"])), 400)
                with app.RUN_LOCK:
                    self.assertEqual(send(action), 409)
                self.assertEqual(send(action), 200)
                server.engine.control.assert_called_once_with("start")
            finally:
                server.shutdown()
                worker.join()
