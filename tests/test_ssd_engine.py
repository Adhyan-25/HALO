import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import providers
import ram_engine
import ssd_engine as ssd


class MappedTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "models").mkdir()
        self.path = self.root / "models/fixture-00001-of-00002.gguf"
        self.second = self.root / "models/fixture-00002-of-00002.gguf"
        for part in [self.path, self.second]:
            part.write_bytes(b"GGUF" + bytes(40))
        self.engine = ram_engine.Engine(self.root, self.root, None, Mock(return_value=None))

    def test_picker_checks_fit_before_replacing_engine(self):
        (self.root / ram_engine.EXE).parent.mkdir(exist_ok=True)
        (self.root / ram_engine.EXE).touch()
        key = ssd.model_info(self.path)["id"]
        self.engine.picked[key] = self.path
        self.engine.token = "unchanged"
        with patch.object(ram_engine, "_ram_gb", return_value=2), \
             patch.object(ssd, "gpu_inventory", return_value={"Vulkan0": ("GPU", 6000)}), \
             patch.object(ram_engine, "_dxgi_adapters", return_value=[dict(name="GPU", free_mib=1800)]), \
             patch.object(ssd, "verify"), patch("subprocess.Popen") as launch, \
             patch("subprocess.CREATE_NO_WINDOW", 0, create=True), patch.object(ssd, "bind_lifetime"):
            result = self.engine.control("placement", key, parallel=3)
            self.assertFalse(result["ramFits"])
            self.assertFalse(result["gpuFits"])
            self.assertEqual(self.engine.token, "unchanged")
            with patch.object(self.engine, "stop") as stop:
                for mode in ("use-ram", "use-gpu"):
                    with self.assertRaisesRegex(ValueError, "memory"):
                        self.engine.control(mode, key, parallel=3)
                stop.assert_not_called()
            launch.return_value.poll.return_value = None
            self.engine.control("use-gpu", key)
            args = launch.call_args.args[0]
            self.assertIn("Vulkan0", args)
            self.assertEqual(args[args.index("--gpu-layers")+1], "all")
            self.assertNotIn("--cpu-moe", args)

    def test_picker_keeps_models_after_the_first_forty(self):
        for i in range(42):
            (self.root / "models" / f"sample-{i}.gguf").write_bytes(b"GGUF" + bytes(32))
        with patch.object(Path, "home", return_value=self.root):
            self.assertEqual(len(self.engine.gguf_choices()), 43)

    def test_split_validation_and_discovery(self):
        with patch.object(Path, "home", return_value=self.root):
            choices = ssd.discover(self.root)
            self.assertEqual(len(choices), 1)
            path, info = next(iter(choices.values()))
            self.assertEqual(path, self.path)
            self.assertEqual(info["size"], 88)
            self.assertNotIn(str(self.root), json.dumps(info))
            with self.assertRaises(ValueError):
                ssd.model_info(self.second)
            self.second.write_bytes(bytes(64))
            self.assertEqual(ssd.discover(self.root), {})
            self.second.unlink()
            with self.assertRaises(ValueError):
                ssd.model_info(self.path)
            with self.assertRaises(ValueError):
                self.engine.open_ssd(False, info["id"])

    def test_cancel_missing_parts_and_tampered_runtime_never_launch(self):
        with patch("subprocess.Popen") as launch:
            self.engine.open_ssd(True, None)
            self.assertIsNone(self.engine.process)
            with self.assertRaises(ValueError):
                ssd.verify(self.root)
            self.engine.file_picker.return_value = [str(self.second)]
            with self.assertRaises(ValueError):
                self.engine.open_ssd(True, None)
            launch.assert_not_called()

    def test_team_private_engines_route_by_identity_and_release_on_last_user(self):
        other = self.root / "external.gguf"
        other.write_bytes(b"GGUF" + bytes(100))
        one, two = (ssd.model_info(p)["id"] for p in (self.path, other))
        self.engine.picked[two] = other
        def launch(_, path, info, cpu, env, token):
            self.assertTrue(cpu)
            process = Mock()
            process.poll.return_value = None
            return Mock(process=process, port=8111 if path == other else 8222,
                        info=info, inventory=Mock(return_value=[dict(info, provider="ssd",
                        json=True, disable_reasoning=False)]))

        with patch.object(Path, "home", return_value=self.root), patch.object(ram_engine, "_ram_gb", return_value=8), \
                patch.object(ssd, "MappedModel", side_effect=launch) as start, \
                patch.object(ram_engine, "engine", self.engine), patch("providers._magnitude_request") as external, \
                ram_engine.AgentModels(self.engine, threading.Event(), gpu=False) as pool:
            with pool.use(one, "ram", 2) as ram, pool.use(two, "ssd", 1) as disk:
                self.assertTrue(ram.mapped.info["resident"])
                self.assertFalse(disk.mapped.info["resident"])
                self.assertNotEqual(ram.token, disk.token)
                self.assertNotEqual(ram.port, disk.port)
                ram_server, disk_server = ram.mapped, disk.mapped
                with pool.use(one, "ram", 2) as shared:
                    self.assertIs(shared, ram)
                self.assertEqual(start.call_count, 2)
                ram_server.stop.assert_not_called()
                disk.request = Mock(return_value=dict(model=two, choices=[dict(message=dict(content="disk"))]))
                result = providers.relay_stage("ssd", two, "text", 100, "reply", strict_zero_cost=True, gguf_engine=disk)
                self.assertEqual(result["text"], "disk")
                with self.assertRaises(providers.ProviderError):
                    providers.relay_stage("ssd", one, "text", 100, "reply", gguf_engine=disk)
                external.assert_not_called()
            self.assertEqual(pool.reserved, 0)
            ram_server.stop.assert_called_once()
            disk_server.stop.assert_called_once()
            self.assertFalse(pool.sessions)
        self.assertIsNone(self.engine.team)

    def test_team_cancel_and_combined_memory_limit(self):
        key = ssd.model_info(self.path)["id"]
        stopped = threading.Event()
        with patch.object(Path, "home", return_value=self.root), patch.object(ram_engine, "_ram_gb", return_value=1.5), \
                patch.object(ssd, "MappedModel") as launch, ram_engine.AgentModels(self.engine, stopped, gpu=False) as pool:
            launch.return_value.process.poll.return_value = None
            launch.return_value.inventory.return_value = [{}]
            with pool.use(key, "ssd", 1):
                with self.assertRaisesRegex(ValueError, "memory"), pool.use(key, "ram", 1):
                    self.fail("Combined RAM limit bypassed")
                pool.cancel()
                self.assertTrue(stopped.is_set())
            launch.return_value.stop.assert_called_once()
        self.assertIsNone(self.engine.team)

    def test_team_picker_never_accepts_changed_files(self):
        other = self.root / "chosen.gguf"
        other.write_bytes(b"GGUF" + bytes(120))
        key = ssd.model_info(other)["id"]
        for file in (self.root / ram_engine.EXE, self.root / "llama/llama-server.exe"):
            file.parent.mkdir(exist_ok=True)
            file.touch()
        self.engine.file_picker.return_value = [str(other)]
        with patch.object(Path, "home", return_value=self.root):
            result = self.engine.control("team-add")
            self.assertIn(key, [row["id"] for row in result["files"]])
            self.assertNotIn(str(self.root), json.dumps(result))
            other.write_bytes(b"GGUF" + bytes(150))
            with ram_engine.AgentModels(self.engine, threading.Event(), gpu=False) as pool:
                with self.assertRaisesRegex(ValueError, "changed"), pool.use(key, "ssd", 1):
                    self.fail("Changed file should be refused")

    def test_vulkan_probe_and_worker_fit_targets(self):
        probe = Mock(stdout=b"  Vulkan0: GPU One (8192 MiB, 6100 MiB free)\r\n  CPU: CPU (4096 MiB, 3000 MiB free)")
        with patch.object(ssd, "verify"), patch("subprocess.run", return_value=probe):
            self.assertEqual(ssd.gpu_inventory(self.root, {}), {"Vulkan0":("GPU One",6100)})
        with patch.object(ssd, "gpu_inventory", return_value={"Vulkan0":("GPU One",6100)}), \
             patch.object(ram_engine, "_dxgi_adapters", return_value=[dict(name="GPU One", free_mib=4864)]), \
             ram_engine.AgentModels(self.engine, threading.Event(), 2) as pool:
            first = pool.plan_gpu(8 * 1024**3, 1)
            self.assertEqual(first, dict(gpu="Vulkan0", gpu_mib=2048, margin=4052))
            pool.sessions["first"] = Mock(plan=first)
            second = pool.plan_gpu(8 * 1024**3, 1)
            self.assertEqual(first, second)
            pool.sessions["second"] = Mock(plan=second)
            self.assertEqual(pool.plan_gpu(8 * 1024**3, 1), {})
        info = dict(ssd.model_info(self.path), **first)
        with patch("subprocess.Popen") as launch, patch.object(ssd, "bind_lifetime"), \
                patch.object(ssd, "verify"), patch("subprocess.CREATE_NO_WINDOW", 0, create=True):
            ssd.MappedModel(self.root, self.path, info, False, {}, "private")
        args = launch.call_args.args[0]
        self.assertEqual(args[args.index("--device")+1],"Vulkan0")
        self.assertEqual(args[args.index("--fit-target")+1],"4052")

    def test_gpu_startup_failure_retries_cpu_and_frees_reservation(self):
        key = ssd.model_info(self.path)["id"]
        def launch(_, path, info, cpu, env, token):
            proc = Mock()
            proc.poll.return_value = None if cpu else 1
            return Mock(process=proc, info=info, inventory=Mock(return_value=[info]))
        with patch.object(Path, "home", return_value=self.root), patch.object(ram_engine, "_ram_gb", return_value=8), \
             patch.object(ssd, "gpu_inventory", return_value={"Vulkan0":("GPU One",6100)}), \
             patch.object(ram_engine, "_dxgi_adapters", return_value=[]), \
             patch.object(ssd, "MappedModel", side_effect=launch) as start, \
             ram_engine.AgentModels(self.engine, threading.Event()) as pool:
            events = []
            with pool.use(key, "auto", 1, events.append) as child:
                self.assertFalse(child.mapped.info["resident"])
                self.assertEqual(pool.vram["Vulkan0"], 0)
                self.assertEqual(events, ["loading","retry-cpu","cpu-ssd"])
                self.assertEqual([c.args[3] for c in start.call_args_list], [False, True])
            self.assertEqual(pool.reserved, 0)

    def test_auto_spills_then_waits_for_headroom(self):
        from concurrent.futures import ThreadPoolExecutor
        key = ssd.model_info(self.path)["id"]
        other = self.root / "models/small.gguf"
        other.write_bytes(b"GGUF" + bytes(40))
        key2 = ssd.model_info(other)["id"]
        with patch.object(Path, "home", return_value=self.root), patch.object(ram_engine, "_ram_gb", return_value=1.5), \
             patch.object(ssd,"MappedModel") as launch, ram_engine.AgentModels(self.engine, threading.Event(), 2, gpu=False) as pool:
            launch.return_value.process.poll.return_value = None
            launch.return_value.inventory.return_value = [{}]
            launch.return_value.info = {"resident":False, "size":44}
            waiting = threading.Event()
            def other_agent():
                with pool.use(key2, "auto", 1, lambda p: waiting.set() if p == "waiting-memory" else None):
                    return True
            with ThreadPoolExecutor(1) as executor:
                with pool.use(key, "auto", 1):
                    self.assertFalse(launch.call_args.args[2]["resident"])
                    future = executor.submit(other_agent)
                    self.assertTrue(waiting.wait(3))
                    self.assertFalse(future.done())
                self.assertTrue(future.result(3))

    def test_live_rebalance_waits_for_shared_turn_and_reuses_released_memory(self):
        first, second = self.root / "models/a.gguf", self.root / "models/b.gguf"
        for path in (first, second):
            path.write_bytes(b"GGUF" + bytes(32))
        keys = [(ssd.model_info(p)["id"], "auto") for p in (first, second)]
        events, servers = [], []

        def launch(_, path, info, cpu, env, token):
            process = Mock(pid=len(servers) + 1)
            process.poll.return_value = None
            server = Mock(path=path, info=info, process=process, inventory=Mock(return_value=[info]))
            servers.append(server)
            return server

        adapter = dict(name="GPU", vram_gb=4, free_mib=1668, processes={})
        with patch.object(Path, "home", return_value=self.root), \
             patch.object(ram_engine, "_ram_gb", return_value=2) as memory, \
             patch.object(ram_engine, "_working_set_mib", return_value=0), \
             patch.object(ssd, "gpu_inventory", return_value={"Vulkan0": ("GPU", 4096)}), \
             patch.object(ram_engine, "_dxgi_adapters", return_value=[adapter]), \
             patch.object(ssd, "MappedModel", side_effect=launch), \
             ram_engine.AgentModels(self.engine, threading.Event(), 2, assignments=keys) as pool:
            with pool.use(*keys[0], 1) as child:
                self.assertFalse(child.mapped.info["resident"])
                self.assertNotIn("gpu", child.plan)
                with pool.turn(child, events.append):
                    with pool.use(*keys[1], 1) as other:
                        self.assertEqual(other.plan["gpu_mib"], 512)
                        self.assertEqual(len(self.engine.resources()["models"]), 2)
                    self.assertEqual(pool.concurrency, 1)
                    self.assertEqual(pool.vram["Vulkan0"], 0)
                    memory.return_value = 4
                    self.assertTrue(self.engine.resources()["models"][0]["pending"])
                    with pool.turn(child, events.append):
                        servers[0].stop.assert_not_called()
                with pool.turn(child, events.append):
                    self.assertEqual(child.plan["gpu_mib"], 512)
                    self.assertTrue(child.mapped.info["resident"])
                    servers[0].stop.assert_called_once()
                    adapter.update(processes={child.process.pid: 173}, free_mib=1200)
                    sample = self.engine.resources()
                    self.assertEqual(sample["models"][0]["vram"], 173)
                    self.assertEqual(sample["vram"], [2896, 4096])
                    self.assertNotIn(str(self.root), json.dumps(sample))
                # Another application puts pressure on both RAM and VRAM.
                memory.return_value = .5
                adapter.update(free_mib=180)
                with pool.turn(child, events.append):
                    self.assertFalse(child.mapped.info["resident"])
                    self.assertNotIn("gpu", child.plan)
                self.assertEqual(events.count("rebalancing"), 2)
                self.assertEqual(events[-1], "cpu-ssd")
            self.assertAlmostEqual(pool.reserved, 0)
            self.assertEqual(pool.vram["Vulkan0"], 0)

    def test_released_vram_increases_fit_target_but_respects_manual_ssd(self):
        key = ssd.model_info(self.path)["id"]
        with patch.object(Path, "home", return_value=self.root), \
             patch.object(ram_engine, "_ram_gb", return_value=8), \
             patch.object(ssd, "gpu_inventory", return_value={"Vulkan0": ("GPU", 8192)}), \
             patch.object(ram_engine, "_dxgi_adapters", return_value=[dict(name="GPU", free_mib=4864)]), \
             patch.object(ssd, "MappedModel") as launch, \
             ram_engine.AgentModels(self.engine, threading.Event(), 2, assignments=[(key, "ssd"), (key, "auto")]) as pool:
            def start(_, path, info, cpu, env, token):
                process = Mock()
                process.poll.return_value = None
                return Mock(info=info, process=process, inventory=Mock(return_value=[info]))
            launch.side_effect = start
            with patch.object(ssd, "model_info", return_value=dict(id=key, size=8 * 1024**3, context=2048)):
                with pool.use(key, "ssd", 1) as child:
                    self.assertEqual(child.plan["gpu_mib"], 2048)
                    with pool.use(key, "auto", 1):
                        with pool.turn(child, None):
                            self.assertEqual(launch.call_count, 2)
                    with pool.turn(child, None):
                        self.assertEqual(child.plan["gpu_mib"], 4096)
                        self.assertFalse(child.mapped.info["resident"])
                        self.assertEqual(launch.call_count, 3)
                    with pool.turn(child, None):
                        self.assertEqual(launch.call_count, 3)

    def test_slot_limits(self):
        for value in (False, True, 1, 2, 3, 4, 5, 6):
            self.assertTrue(ram_engine.valid_slots(value))
        for value in (0, -1, "2", 2.5, 7, None):
            self.assertFalse(ram_engine.valid_slots(value))

    def test_resident_parallel_load_and_memory_guard(self):
        self.engine.file_picker.return_value = [str(self.path)]
        with patch("ram_engine._ram_gb", return_value=1), self.assertRaisesRegex(ValueError, "free memory"):
            self.engine.open_ssd(True, None, resident=True)
        with patch("ram_engine._ram_gb", return_value=12), patch("subprocess.Popen") as launch, \
                patch.object(ssd, "bind_lifetime"), patch.object(ssd, "verify"), \
                patch("subprocess.CREATE_NO_WINDOW", 0, create=True):
            self.engine.open_ssd(True, None, resident=True, parallel=True)
        args = launch.call_args.args[0]
        for flag, value in [("--load-mode","none"),("--lazy-mode","off"),("--parallel","2"),("-c","8192")]:
            self.assertEqual(args[args.index(flag)+1], value)

    def test_offline_args_lifetime_and_ready_identity(self):
        info = ssd.model_info(self.path)
        with patch("subprocess.Popen") as launch, patch.object(ssd, "bind_lifetime"), \
                patch.object(ssd, "verify"), patch("subprocess.CREATE_NO_WINDOW", 0, create=True):
            model = ssd.MappedModel(self.root, self.path, info, True, {}, "private-token")
        args = launch.call_args.args[0]
        self.assertNotIn("private-token", args)
        for arg in ["mmap", "--offline", "--no-agent", "127.0.0.1", "--cpu-moe", "--lazy-mode", "--device"]:
            self.assertIn(arg, args)
        self.assertEqual(model.inventory(Mock(side_effect=ConnectionRefusedError)), [])
        with self.assertRaises(ValueError):
            model.inventory(Mock(return_value={"data": [{"id": "wrong"}]}))
        self.assertEqual(model.inventory(Mock(return_value={"data": [info]}))[0]["provider"], "ssd")
        self.engine.mapped, self.engine.process = Mock(), launch.return_value
        handle = self.engine.mapped
        self.engine.close()
        handle.stop.assert_called_once()
        self.assertIsNone(self.engine.process)

    def test_local_only_pinned_reply_no_external_fallback(self):
        info = ssd.model_info(self.path)
        key = info["id"]
        self.engine.mapped = Mock(info=info)
        self.engine.mapped.inventory.return_value = [dict(info, provider="ssd", disable_reasoning=False, json=True)]
        self.engine.request = Mock(return_value=dict(model=key, choices=[dict(message=dict(content="41"))]))
        with patch.object(ram_engine, "engine", self.engine), patch("providers._magnitude_request") as external:
            result = providers.relay_stage("ssd", key, "test", 4096, "reply", strict_zero_cost=True)
            self.assertEqual(result["text"], "41")
            self.assertEqual(self.engine.request.call_args.args[1]["max_tokens"], info["context"] - 384 - len("test"))
            providers.relay_stage("ssd", key, "test", 1000, "reply", strict_zero_cost=True)
            self.assertEqual(self.engine.request.call_args.args[1]["max_tokens"], 1000)
            providers.relay_stage("ssd", key, "test", 320, "reply", strict_zero_cost=True)
            self.assertEqual(self.engine.request.call_args.args[1]["max_tokens"], 320)
            with self.assertRaises(ValueError):
                providers.relay_stage("ssd", key, "test", 100, api_key="no")
            with self.assertRaises(providers.ProviderError):
                providers.relay_stage("magnitude", key, "test", 100)
            with self.assertRaises(providers.ProviderError):
                providers.relay_stage("ssd", "local:other", "test", 100)
            self.engine.request.return_value["model"] = "other"
            with self.assertRaises(providers.ProviderError):
                providers.relay_stage("ssd", key, "test", 100)
            external.assert_not_called()
