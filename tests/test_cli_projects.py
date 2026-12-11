"""Offline terminal -> actual local Projects and relay endpoints on POSIX."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

import app
import projects


@unittest.skipUnless(projects.supported() and shutil.which("node"), "Requires POSIX Projects and Node")
class TerminalProjectTest(unittest.TestCase):
    def test_only_approved_lines_cross_the_relay(self):
        script = Path(__file__).resolve().parents[1] / "tools" / "halo-cli.cjs"
        calls = []

        def relay(provider, model, prompt, *args, **kwargs):
            calls.append(prompt)
            return {"text": "Blue [S1]", "model": model, "input_tokens": 10, "output_tokens": 3}

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "fixture"
            root.mkdir()
            (root / "notes.md").write_text("PRIVATE\nBlue\nUNAPPROVED\n")
            with patch.object(app, "discover_local_model"), patch.object(app, "DATA", Path(temp) / "data"), patch.object(app, "relay_stage", relay), \
                    patch.object(app, "server_providers", return_value={"gemini": True}), \
                    app.create_server(0, project_roots=[str(root)]) as server:
                threading.Thread(target=server.serve_forever, daemon=True).start()
                try:
                    args = ["node", str(script), "run", "--model", "gemini:fixture", "--allow-cloud",
                            "gemini:fixture", "--port", str(server.server_port), "--json", "--project"]
                    for project, code in [("p1", 0), ("p2", 2)]:
                        result = subprocess.run(args + [project, "--excerpt", "notes.md:2-2", "Color?"],
                                                capture_output=True, text=True, timeout=20)
                        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                        if code == 0:
                            self.assertEqual(json.loads(result.stdout)["sources"][0]["path"], "notes.md")
                    self.assertEqual(len(calls), 1)
                    self.assertIn("Blue", calls[0])
                    self.assertNotIn("PRIVATE", calls[0])
                    self.assertNotIn("UNAPPROVED", calls[0])
                finally:
                    server.shutdown()
