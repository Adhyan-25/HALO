"""Exercise real Git with a disposable bare remote and no external traffic."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import project_sync as sync
from project_tools import Folder, Refused


@unittest.skipUnless(shutil.which("git"),"Git required")
class GitSync(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.remote = self.base/"origin.git"
        self.local = self.base/"local"
        self.local.mkdir()
        self.git(self.base,"init","--bare","--initial-branch=main",str(self.remote))
        self.git(self.base,"clone",str(self.remote),"source")
        self.source = self.base/"source"
        self.record("first")
        self.reviews = []
        self.allowed = True
        self.folder = Folder(self.local,self.review)
        original = sync._git
        def offline(root,*args,**kw):
            url = "https://github.com/example/demo.git"
            if args[:2] == ("ls-remote","--get-url"):
                return original(root,*args,**kw)
            if args[0] == "fetch":
                assert "origin" in args
                args = tuple(url if a == "origin" else a for a in args)
            if args[0] in ("clone","fetch","ls-remote","push"):
                assert url in args
                args = tuple(str(self.remote) if a == url else a for a in args)
                with patch.object(sync,"PROTOCOLS","file"):
                    value = original(root,*args,**kw)
                if args[0] == "clone":
                    self.git(root,"remote","set-url","origin",url)
                return value
            return original(root,*args,**kw)
        mock = patch.object(sync,"_git",offline)
        mock.start()
        self.addCleanup(mock.stop)
        self.state = {}
        self.run_sync("clone")
        self.git(self.local,"config","user.email","fixture@example.invalid")
        self.git(self.local,"config","user.name","Test")

    def git(self,cwd,*args):
        return subprocess.check_output(["git",*args],cwd=cwd,stderr=subprocess.PIPE,text=True).strip()

    def record(self,text):
        (self.source/"hello.md").write_text(text)
        self.git(self.source,"add","hello.md")
        self.git(self.source,"-c","user.name=Test","-c","user.email=test@example.invalid","commit","-m","fixture")
        self.git(self.source,"push","origin","main")

    def review(self,root,model,action,detail):
        self.reviews.append((action,detail))
        return self.allowed

    def run_sync(self,action,**opts):
        self.state = sync.request(self.folder,dict(self.state,repo="example/demo",action=action,**opts))

    def test_pull_commit_push(self):
        self.record("second")
        self.allowed = False
        with self.assertRaises(Refused):
            self.run_sync("pull")
        self.assertEqual((self.local/"hello.md").read_text(),"first")
        self.allowed = True
        self.run_sync("pull")
        self.assertEqual((self.local/"hello.md").read_text(),"second")
        (self.local/"note.md").write_text("one change")
        (self.local/"other.md").write_text("leave me")
        (self.local/".env").write_text("synthetic")
        self.run_sync("status")
        self.assertNotIn(".env",self.state["files"])
        with self.assertRaises(Refused):
            self.run_sync("pull")
        self.allowed = False
        with self.assertRaises(Refused):
            self.run_sync("commit",files=["note.md"],message="note")
        self.assertEqual(self.git(self.local,"diff","--cached","--name-only"),"")
        self.allowed = True
        self.run_sync("commit",files=["note.md"],message="note")
        self.assertIn("+one change",self.reviews[-1][1])
        self.assertEqual(self.git(self.local,"show","--format=","--name-only","HEAD"),"note.md")
        self.allowed = False
        with self.assertRaises(Refused):
            self.run_sync("push")
        self.assertNotEqual(self.git(self.remote,"rev-parse","main"),self.state["head"])
        self.allowed = True
        self.run_sync("push")
        self.assertEqual(self.git(self.remote,"rev-parse","main"),self.state["head"])

    def test_conflicts_and_scope(self):
        with self.assertRaises(Refused):
            sync.request(self.folder,dict(action="status",repo="another/repo"))
        with self.assertRaises(Refused):
            self.run_sync("commit",files=["../escape.md"],message="bad")
        (self.local/"hello.md").write_text("local")
        self.run_sync("commit",files=["hello.md"],message="local")
        self.record("upstream")
        with self.assertRaises(Refused):
            self.run_sync("push")
        self.assertEqual(self.git(self.remote,"show","main:hello.md"),"upstream")


    def test_block_staged_and_expired(self):
        (self.local/"notes.md").write_text("already staged")
        self.git(self.local,"add","notes.md")
        (self.local/"hello.md").write_text("changed")
        with self.assertRaisesRegex(Refused,"unstage"):
            self.run_sync("commit",files=["hello.md"],message="local")
        self.assertEqual(self.git(self.local,"diff","--cached","--name-only"),"notes.md")
        self.folder.expires = 0
        with self.assertRaisesRegex(Refused,"expired"):
            self.run_sync("status")

    def test_edit_during_approval(self):
        path = self.local/"hello.md"
        path.write_text("reviewed")
        def change(*_):
            path.write_text("later change")
            return True
        self.folder.approve = change
        with self.assertRaisesRegex(Refused, "changed during review"):
            self.run_sync("commit",files=["hello.md"],message="fixture")
        self.assertEqual(self.git(self.local,"diff","--cached","--name-only"),"")
        self.assertEqual(self.git(self.local,"rev-parse","HEAD"),self.state["head"])
