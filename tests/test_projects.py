from contextlib import closing
import http.client
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import app
import projects as feature


@unittest.skipUnless(feature.supported(), "Secure descriptor-relative Projects access requires POSIX")
class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parent = Path(self.tmp.name).resolve()
        self.root = self.parent / "project"
        self.root.mkdir()
        (self.root / "src").mkdir()
        (self.root / "src" / "main.py").write_text("print('hi')\n")
        self.repo = feature.approve_roots([str(self.root)])["p1"]

    def test_listing_and_read_are_relative_and_bounded(self):
        (self.root / ".env").write_text("secret")
        (self.root / "creds.json").write_text("secret")
        (self.root / "huge.txt").write_bytes(b"x" * (feature.MAX_FILE + 1))
        (self.root / "binary.txt").write_bytes(b"contains\x00binary")
        self.assertEqual(self.repo.files()["files"], [{"path": "binary.txt", "bytes": 15}, {"path": "src/main.py", "bytes": 12}])
        self.assertEqual(self.repo.read("src/main.py"), {"path": "src/main.py", "bytes": 12, "text": "print('hi')\n"})
        for name in ["../not-mine.py", "/etc/hostname", "src/../src/main.py", "C:\\Windows\\news.txt",
                     ".env", "creds.json", "huge.txt", "binary.txt", "src//main.py"]:
            with self.subTest(name=name), self.assertRaises(feature.ProjectError):
                self.repo.read(name)

    def test_links_and_renamed_root_do_not_expose_files(self):
        outside = self.parent / "outside"
        outside.mkdir()
        (outside / "outside.txt").write_text("no")
        (self.root / "link").symlink_to(outside, target_is_directory=True)
        (self.root / "apparent.txt").symlink_to(outside / "outside.txt")
        os.link(outside / "outside.txt", self.root / "hard.txt")
        os.mkfifo(self.root / "fixture.txt")
        for path in ("link/outside.txt", "apparent.txt", "hard.txt", "fixture.txt"):
            with self.subTest(path=path), self.assertRaises(feature.ProjectError):
                self.repo.read(path)
        self.assertEqual([file["path"] for file in self.repo.files()["files"]], ["src/main.py"])
        self.root.rename(self.parent / "original")
        self.root.mkdir()
        (self.root / "new.txt").write_text("do not read")
        with self.assertRaises(feature.ProjectError):
            self.repo.files()

    def test_git_loose_and_packed_metadata_and_no_worktree_escape(self):
        git = self.root / ".git"
        (git / "refs/heads/team").mkdir(parents=True)
        (git / "HEAD").write_text("ref: refs/heads/team/main\n")
        (git / "refs/heads/team/main").write_text("a" * 40+"\n")
        self.assertEqual(self.repo.git(), {"branch": "team/main", "head": "a" * 40})
        (git / "refs/heads/team/main").unlink()
        (git / "packed-refs").write_text("# packed\n"+"b" * 40+" refs/heads/team/main\n")
        self.assertEqual(self.repo.git(), {"branch": "team/main", "head": "b" * 40})
        (git / "HEAD").write_text("f" * 64+"\n")
        self.assertEqual(self.repo.git(), {"branch": None, "head": "f" * 64})
        (git / "HEAD").write_text("ref: refs/heads/../../../outside.txt\n")
        self.assertIsNone(self.repo.git())

    def test_single_directory_listing_global_bound(self):
        for index in range(12):
            (self.root / f"fixture{index}.txt").write_text("bounded")
        with patch.object(feature,"MAX_FILES",4):
            result=self.repo.files()
        self.assertEqual(len(result["files"]),4)
        self.assertTrue(result["truncated"])

    def test_project_root_symlink_is_not_approved(self):
        linked=self.parent / "alias"
        linked.symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(feature.ProjectError):
            feature.approve_roots([str(linked)])

    def test_unsupported_platform_cannot_approve_a_folder(self):
        with patch.object(feature,"supported",return_value=False):
            self.assertEqual(feature.approve_roots([]),{})
            with self.assertRaises(feature.ProjectError):
                feature.approve_roots([str(self.root)])

    def test_loopback_explicit_header_and_project_id_required(self):
        with patch.object(app,"DATA",self.parent / "halo"), patch.object(app,"discover_local_model"):
            server = app.create_server(0, project_roots=[str(self.root)])
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        def get(path, headers=None, method="GET"):
            with closing(http.client.HTTPConnection("127.0.0.1", server.server_port)) as client:
                client.request(method,path,headers=headers or {})
                response = client.getresponse()
                return response.status, json.loads(response.read())
        try:
            access = {"X-HALO-Project":"read-only"}
            self.assertEqual(get("/api/projects")[0],403)
            self.assertEqual(get("/api/projects",{**access,"Origin":"https://elsewhere.invalid"})[0],403)
            self.assertEqual(get("/api/projects",{**access,"Sec-Fetch-Site":"cross-site"})[0],403)
            self.assertEqual(get("/api/projects",access),(200,{"projects":[{"id":"p1","name":"project","git":None}]}))
            self.assertEqual(get("/api/projects/files?project=p1",access)[0],200)
            self.assertEqual(get("/api/projects/read?project=p1&path=src%2Fmain.py",access)[1]["text"],"print('hi')\n")
            for path in ("/api/projects/files?project=..", "/api/projects/files?project=p1&project=p2",
                         "/api/projects/read?project=p1&path=%2e%2e%2Fetc%2Fhostname",
                         "/api/projects/read?project=p1&path=%2fetc%2fhostname", "/api/projects?root=/etc"):
                self.assertNotEqual(get(path,access)[0],200,path)
            self.assertEqual(get("/api/projects",access,"POST")[0],404)
        finally:
            server.shutdown()
            worker.join()
            server.server_close()
