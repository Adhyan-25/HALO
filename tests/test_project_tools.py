from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

import projects
from project_tools import Actions, Folder, Refused


class ProjectToolsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "hello.txt"
        self.file.write_bytes(b"first\r\nsecond\r\n")
        self.review = Mock(return_value=True)
        self.actions = Actions(Folder(self.root, self.review), "fixture", "node")
        self.edit = dict(path="hello.txt", old_text="second", new_text="last")

    def read(self):
        return self.actions.perform("read_file", {"path":"hello.txt"})

    def test_each_action_requires_approval_and_edits_require_a_read(self):
        with self.assertRaises(Refused):
            self.actions.perform("edit_file", self.edit)
        self.review.return_value = False
        with self.assertRaises(Refused):
            self.read()
        self.assertFalse(self.actions.reads)
        self.review.return_value = True
        self.read()
        self.review.return_value = False
        with self.assertRaises(Refused):
            self.actions.perform("edit_file", self.edit)
        self.assertIn("-second\n+last", self.review.call_args.args[-1])
        self.assertEqual(self.file.read_bytes(), b"first\r\nsecond\r\n")
        with self.assertRaises(Refused):
            self.actions.perform("run_cli", {"command":"node --version"})
        self.assertEqual(self.review.call_count, 4)

    def test_no_overwrite_after_external_change(self):
        self.read()
        self.review.side_effect = lambda *_: self.file.write_text("other") > 0
        with self.assertRaises(Refused):
            self.actions.perform("edit_file", self.edit)
        self.assertEqual(self.file.read_text(), "other")

    def test_bounded_paths_and_commands(self):
        for path in ["../outside.txt", "a/../hello.txt", "C:/outside.txt", "a\\hello.txt", "CON.txt",
                     ".env", ".git/config", "secret.txt", "file.txt:stream"]:
            with self.subTest(path=path), self.assertRaises((projects.ProjectError, Refused)):
                self.actions.perform("read_file", {"path":path})
        for cmd in ["npm test && dir", "node --eval", "git push", "npm run build\n"]:
            with self.subTest(cmd=cmd), self.assertRaises(Refused):
                self.actions.perform("run_cli", {"command":cmd})
        self.review.assert_not_called()

    def test_hard_links_filtered_and_edits_preserve_crlf(self):
        (self.root / "duplicate.txt").hardlink_to(self.file)
        with self.assertRaises(Refused):
            self.read()
        (self.root / "duplicate.txt").unlink()
        self.read()
        self.actions.perform("edit_file", self.edit)
        self.assertEqual(self.file.read_bytes(), b"first\r\nlast\r\n")
        self.assertEqual(self.actions.audit, ["Read hello.txt","Edited hello.txt"])
