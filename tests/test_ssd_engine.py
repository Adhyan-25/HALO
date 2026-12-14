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
                ram_engine.AgentModels(self.engine, threading.Event()) as pool:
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
                patch.object(ssd, "MappedModel") as launch, ram_engine.AgentModels(self.engine, stopped) as pool:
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
            with ram_engine.AgentModels(self.engine, threading.Event()) as pool:
                with self.assertRaisesRegex(ValueError, "changed"), pool.use(key, "ssd", 1):
                    self.fail("Changed file should be refused")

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
            self.assertEqual(self.engine.request.call_args.args[1]["max_tokens"], 512)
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
