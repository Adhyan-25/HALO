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

    def test_search_is_approved_bounded_and_does_not_grant_edit(self):
        reviewer = self.actions.reviewer("Code reviewer")
        self.file.write_bytes(b"header\r\n" + b"second\r\n" * 18)
        found = reviewer.perform("search_file", dict(path="hello.txt", query="second"))
        self.assertEqual(len(found), 10)
        self.assertEqual(found[0], dict(offset=8, line=2, text="second\r\n"))
        self.review.assert_called_once()
        self.assertFalse(reviewer.reads)

    def test_create_requires_approval_and_never_overwrites(self):
        args = {"path":"new.txt", "text":"new contents"}
        self.review.return_value = False
        with self.assertRaises(Refused):
            self.actions.perform("create_file", args)
        self.assertFalse((self.root / "new.txt").exists())
        self.review.return_value = True
        self.actions.perform("create_file", args)
        with self.assertRaises(FileExistsError):
            self.actions.perform("create_file", dict(args, text="other"))
        self.assertEqual((self.root / "new.txt").read_text(), args["text"])

    def test_subagents_cannot_mutate_and_share_stop_on_denial(self):
        reviewer = self.actions.reviewer("Test reviewer")
        for name in ("create_file", "edit_file", "run_cli"):
            with self.assertRaises(Refused):
                reviewer.perform(name, {})
        self.review.assert_not_called()
        self.review.return_value = False
        with self.assertRaises(Refused):
            reviewer.perform("list_files", {})
        with self.assertRaises(Refused):
            self.read()
        self.review.assert_called_once()

    def test_parallel_review_and_single_lead(self):
        import threading
        from unittest.mock import patch
        import pi_document
        barrier = threading.Barrier(2, timeout=5)
        def stage(body, actions):
            if actions is self.actions:
                self.assertTrue(actions.read_only)
                self.assertIn("Code reviewer: found", body["prompt"])
                self.assertIn("Test reviewer: found", body["prompt"])
                self.assertFalse(actions.reads)
            else:
                barrier.wait()
                actions.perform("read_file", {"path":"hello.txt"})
            return dict(text="found", input_tokens=3, output_tokens=5)
        with patch.object(pi_document, "_interactive_stage", side_effect=stage):
            result = pi_document.agent_stage(dict(provider="ssd", modelId="local:test", prompt="test",
                                                 workflow="review", maxTokens=100), self.actions)
        self.assertEqual(result["input_tokens"], 9)
        self.assertEqual(result["output_tokens"], 15)
        self.assertEqual(len(self.actions.audit), 4)
        self.assertEqual(self.review.call_count, 2)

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
