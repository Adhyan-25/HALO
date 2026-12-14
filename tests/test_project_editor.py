from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from project_editor import request
from project_tools import Folder, Refused


class EditorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.review = Mock(return_value=True)
        self.folder = Folder(self.root, self.review)
        self.path = self.root / "readme.md"
        self.path.write_bytes(b"one\r\ntwo\r\n")

    def call(self, action, **kw):
        return request(self.folder, dict(action=action, **kw))

    def test_folder_scope(self):
        (self.root / "src").mkdir()
        (self.root / ".env").touch()
        (self.root / "token.txt").touch()
        self.assertEqual(self.call("list", path="")["items"], ["src/", "readme.md"])
        for path in ["../etc.txt", "token.txt", ".env", "src/CON.txt", "c:/notes.txt", "foo.exe"]:
            with self.assertRaises(Refused):
                self.call("read", path=path)
        self.folder.expires = 0
        with self.assertRaises(Refused):
            self.call("read", path="readme.md")

    def test_save_approval_and_disk_conflict(self):
        row = self.call("read", path="readme.md")
        self.assertEqual(row["text"], "one\r\ntwo\r\n")
        edit = dict(path="readme.md", revision=row["revision"], text="one\nthree\n")
        self.review.return_value = False
        with self.assertRaises(Refused):
            self.call("save", **edit)
        self.assertEqual(self.path.read_bytes(), b"one\r\ntwo\r\n")
        self.review.return_value = True
        self.call("save", **edit)
        self.assertEqual(self.path.read_bytes(), b"one\r\nthree\r\n")
        self.assertIn("+three", self.review.call_args.args[-1])
        with self.assertRaises(Refused):
            self.call("save", **edit)
        with self.assertRaises(Refused):
            self.call("save", path="readme.md", revision=None, text="overwrite")
        self.call("save", path="app.py", revision=None, text="x=1")
        self.assertEqual((self.root / "app.py").read_text(), "x=1")

    def test_review_agent_changes(self):
        from project_tools import Actions
        worker = Actions(self.folder, "local", None)
        worker.perform("read_file", {"path":"readme.md"})
        worker.perform("edit_file", {"path":"readme.md", "old_text":"two", "new_text":"changed"})
        self.assertEqual(self.call("list", path="")["changed"], ["readme.md"])
        shown = self.call("read", path="readme.md")
        self.assertIn("two", shown["previous"])
        self.assertIn("changed", shown["text"])

    def test_denial_and_limits(self):
        self.review.return_value = False
        for action, path in [("list",""), ("read","readme.md")]:
            with self.assertRaises(Refused):
                self.call(action, path=path)
        self.review.return_value = True
        for text in ["\0", "a"*131073]:
            with self.assertRaises(Refused):
                self.call("save", path="large.txt", revision=None, text=text)
        self.assertFalse((self.root / "large.txt").exists())
