"""Offline action replay with a disposable, synthetic Git repository."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from projects import supported


@unittest.skipUnless(supported() and shutil.which("git", path=os.defpath), "POSIX Git required")
class ReplayTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.temp = Path(folder.name)
        self.project = self.temp / "project"
        self.project.mkdir()
        self.git("init", "--quiet", "--template=")
        (self.project / "sample.txt").write_text("old\n", encoding="utf-8")
        (self.project / "unrelated.txt").write_text("not copied\n", encoding="utf-8")
        (self.project / "link.txt").symlink_to("unrelated.txt")
        (self.project / "private-key.txt").write_text("synthetic private fixture\n", encoding="utf-8")
        self.git("add", ".")
        self.git("-c", "user.name=fixture", "-c", "user.email=fixture@example.test", "commit", "-qm", "baseline")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.patch = self.temp / "proposal.diff"
        self.proposal()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.project), *args], text=True)

    def proposal(self, path="sample.txt", content="new"):
        self.patch.write_text(f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"
                              f"@@ -1 +1 @@\n-old\n+{content}\n", encoding="utf-8")

    def cli(self, *args, approved=True, scratch_parent=None):
        command = [sys.executable, "-B", "-m", "halo_replay", "--patch", str(self.patch)]
        if approved:
            command += ["--project-root", str(self.project)]
        env = dict(os.environ, TMPDIR=str(scratch_parent or self.temp))
        return subprocess.run(command + list(args), check=False, capture_output=True, text=True,
                              env=env, cwd=Path(__file__).resolve().parents[1], timeout=12)

    def preview(self):
        result = self.cli("preview")
        self.assertEqual(result.returncode, 0, result.stderr)
        token = re.search(r"^Approval SHA-256: ([0-9a-f]{64})$", result.stdout, re.M)
        self.assertIsNotNone(token, result.stdout)
        return token[1], result.stdout

    def test_preview_and_apply_exact_patch_only_to_scratch(self):
        (self.project / "sample.txt").write_text("dirty active file\n")
        original = self.git("status", "--porcelain")
        approve, output = self.preview()
        self.assertIn(self.base, output)
        self.assertIn(hashlib.sha256(b"old\n").hexdigest(), output)
        self.assertIn("+new", output)
        self.assertEqual(self.git("status", "--porcelain"), original)
        self.assertNotIn("Worktree:", output)
        self.assertNotEqual(self.cli("apply").returncode, 0)
        self.assertNotEqual(self.cli("apply", "--approve", "0" * 64).returncode, 0)
        self.assertEqual(sorted(item.name for item in self.temp.iterdir()), ["project", "proposal.diff"])
        result = self.cli("apply", "--approve", approve)
        self.assertEqual(result.returncode, 0, result.stderr)
        scratch = Path(re.search(r"^Worktree: (.+)$", result.stdout, re.M)[1])
        self.assertNotEqual(scratch, self.project)
        self.assertEqual((scratch / "sample.txt").read_text(), "new\n")
        self.assertFalse((scratch / "unrelated.txt").exists())
        status = subprocess.check_output(["git", "-C", str(scratch), "status", "--porcelain"], text=True)
        self.assertEqual(status, "M  sample.txt\n")
        self.assertEqual(self.git("rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(self.git("status", "--porcelain"), original)
        self.assertEqual((self.project / "sample.txt").read_text(), "dirty active file\n")

    def test_approval_is_invalid_after_patch_or_base_change(self):
        token, _ = self.preview()
        self.proposal(content="different")
        self.assertNotEqual(self.cli("apply", "--approve", token).returncode, 0)
        self.proposal()
        self.git("-c", "user.name=fixture", "-c", "user.email=fixture@example.test",
                 "commit", "--allow-empty", "-qm", "different base")
        self.assertNotEqual(self.cli("apply", "--approve", token).returncode, 0)
        self.assertEqual((self.project / "sample.txt").read_text(), "old\n")

    def test_scope_and_patch_kinds_fail_closed(self):
        self.assertNotEqual(self.cli("preview", approved=False).returncode, 0)
        for path in ("../sample.txt", "unknown.txt", "private-key.txt", "link.txt"):
            with self.subTest(path=path):
                self.proposal(path)
                self.assertNotEqual(self.cli("preview").returncode, 0)
        for change in ("deleted file mode 100644", "new file mode 100644",
                       "old mode 100644\nnew mode 100755", "rename from sample.txt\nrename to elsewhere.txt",
                       "GIT binary patch"):
            with self.subTest(change=change):
                self.patch.write_text("diff --git a/sample.txt b/sample.txt\n" + change + "\n")
                self.assertNotEqual(self.cli("preview").returncode, 0)
        self.proposal()
        with self.patch.open("a") as patch:
            patch.write("--- /dev/null\n+++ b/extra.txt\n@@ -0,0 +1 @@\n+not approved\n")
        self.assertNotEqual(self.cli("preview").returncode, 0)
        self.assertEqual(sorted(item.name for item in self.temp.iterdir()), ["project", "proposal.diff"])

    def test_even_a_configured_source_hook_is_outside_git_environment(self):
        marker = self.temp / "hook-ran"
        hook = self.temp / "hook"
        hook.write_text(f"#!/bin/sh\nprintf fixture > '{marker}'\n")
        hook.chmod(0o755)
        self.git("config", "core.fsmonitor", str(hook))
        token, _ = self.preview()
        result = self.cli("apply", "--approve", token)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(marker.exists())

    def test_scratch_directory_cannot_be_inside_source(self):
        result = self.cli("preview", scratch_parent=self.project)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("outside the source checkout", result.stderr)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_unapplicable_patch_is_rejected_before_approval(self):
        self.proposal()
        original = self.patch.read_text()
        self.patch.write_text(original.replace("-old\n", "-unexpected\n"))
        self.assertNotEqual(self.cli("preview").returncode, 0)
        self.assertEqual((self.project / "sample.txt").read_text(), "old\n")


if __name__ == "__main__":
    unittest.main()
