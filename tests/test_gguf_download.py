from hashlib import sha256
from io import BytesIO
from pathlib import Path
import tempfile
from threading import Event
import unittest
from unittest.mock import Mock, patch

import gguf_download as download
import ram_engine
import ssd_engine


class GGUFDownloads(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cancel = Event()
        self.report = Mock()
        self.weights = [b"GGUF" + bytes([i]) * 40 for i in range(2)]
        self.parts = [(f"repo/name-{i:05}-of-00002.gguf", len(data), sha256(data).hexdigest())
                      for i, data in enumerate(self.weights, 1)]
        self.catalog = {"fixture": ("owner/repo", "1"*40, self.parts)}
        self.engine = ram_engine.Engine(self.root, self.root, Mock())

    def test_all_sizes_offered_even_with_low_memory_and_low_disk(self):
        for file in (self.root / ram_engine.EXE, self.root / "llama/llama-server.exe"):
            file.parent.mkdir()
            file.touch()
        with patch("ram_engine._ram_gb", return_value=0), patch("shutil.disk_usage", return_value=Mock(free=1)), \
                patch.object(Path, "home", return_value=self.root), patch("urllib.request.urlopen") as connect:
            options = self.engine.control("status")["catalog"]
            self.assertEqual(len(options), 17)
            self.assertEqual(next(r for r in options if r["name"]=="Qwen3 Coder 480B-A35B")["parts"], 6)
            self.assertEqual(options[-1]["parts"], 13)
            self.assertGreater(options[-1]["size"], 400 * 10**9)
            with self.assertRaisesRegex(ValueError, "disk space"):
                self.engine.control("ssd-download", options[-1]["name"])
            with self.assertRaises(ValueError):
                self.engine.control("ssd-download", "https://example.com/not-a-model")
            connect.assert_not_called()
        for repo, revision, files in download.MODELS.values():
            self.assertRegex(revision, r"^[a-f0-9]{40}$")
            for i, (remote, size, expected) in enumerate(files, 1):
                self.assertNotIn("..", remote)
                self.assertRegex(expected, r"^[a-f0-9]{64}$")
                self.assertGreater(size, 0)
                if len(files) > 1:
                    self.assertTrue(remote.endswith(f"-{i:05}-of-{len(files):05}.gguf"))

    def transfer(self):
        with patch.object(download, "MODELS", self.catalog), patch("gguf_download.check_space"):
            return download.download(self.root, "fixture", self.cancel, self.report)

    def response(self, data, offset=0):
        stream = BytesIO(data[offset:])
        stream.status = 206 if offset else 200
        stream.headers = {"Content-Range": f"bytes {offset}-{len(data)-1}/{len(data)}"}
        return stream

    @patch("urllib.request.urlopen")
    def test_resume_and_reuse_verified_shards_without_merging(self, fetch):
        fetch.side_effect = [self.response(self.weights[0]), self.response(self.weights[1]), self.response(self.weights[1], 8)]
        with patch.object(download, "BLOCK", 8):
            self.report.side_effect = lambda count, checking: self.cancel.set() if count >= 52 else None
            self.assertIsNone(self.transfer())
        self.assertEqual(len(list(self.root.rglob("*.gguf"))), 1)
        self.cancel.clear()
        self.report.side_effect = None
        file = self.transfer()
        self.assertEqual(fetch.call_args.args[0].get_header("Range"), "bytes=8-")
        self.assertEqual(ssd_engine.model_info(file)["size"], 88)
        self.assertEqual(self.transfer(), file)
        self.assertEqual(fetch.call_count, 3)
        self.assertFalse(list(self.root.rglob("*.part")))

    @patch("urllib.request.urlopen")
    def test_corruption_and_conflicts(self, fetch):
        fetch.return_value = self.response(b"x"*44)
        with self.assertRaisesRegex(ValueError, "verification failed"):
            self.transfer()
        self.assertFalse(list(self.root.rglob("*.gguf")))
        file = self.root / "HALO-repo" / Path(self.parts[0][0]).name
        file.write_bytes(b"personal data")
        with self.assertRaisesRegex(ValueError, "existing model"):
            self.transfer()
        self.assertEqual(file.read_bytes(), b"personal data")
        self.assertEqual(fetch.call_count, 1)
