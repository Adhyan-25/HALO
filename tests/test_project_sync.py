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
        self.assertIn("Not run in this session",self.reviews[-1][1])
        self.assertEqual(self.git(self.local,"show","--format=","--name-only","HEAD"),"note.md")
        self.allowed = False
        with self.assertRaises(Refused):
            self.run_sync("push")
        self.assertNotEqual(self.git(self.remote,"rev-parse","main"),self.state["head"])
        self.allowed = True
        self.run_sync("push")
        self.assertEqual(self.git(self.remote,"rev-parse","main"),self.state["head"])

    def test_checks_and_branch_change_during_review(self):
        import project_editor
        (self.local/"hello.md").write_text("revised")
        with patch.object(project_editor, "_command", return_value=["node", "--test"]), \
                patch.object(project_editor, "run_command", return_value={"exit":1, "output":"private"}):
            project_editor.terminal(self.folder,"node --test","node",lambda _: None)
            self.allowed = False
            project_editor.terminal(self.folder,"node --test","node",lambda _: None)
        def switch(root, model, action, detail):
            self.assertIn("Failed (exit 1)",detail)
            self.assertIn("Skipped",detail)
            self.assertNotIn("private",detail)
            self.assertIn(str(self.local),detail)
            self.assertIn("+revised",detail)
            self.git(self.local,"switch","-c","different")
            return True
        self.folder.approve = switch
        with self.assertRaisesRegex(Refused,"changed during review"):
            self.run_sync("commit",files=["hello.md"],message="test")
        self.assertEqual(self.git(self.local,"rev-parse","HEAD"),self.state["head"])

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


    def test_branches_worktrees_and_pr(self):
        self.allowed = False
        with self.assertRaises(Refused):
            self.run_sync("branch",name="review")
        self.assertEqual(self.git(self.local,"branch","--show-current"),"main")
        self.allowed = True
        self.run_sync("branch",name="review")
        self.assertEqual(self.state["branch"],"review")
        self.run_sync("switch",name="main")
        (self.local/"hello.md").write_text("uncommitted")
        with self.assertRaises(Refused):
            self.run_sync("switch",name="review")
        target = self.base/"isolated"
        target.mkdir()
        other = Folder(target,self.review)
        req = dict(self.state,repo="example/demo",action="worktree",name="feature/test")
        self.allowed = False
        with self.assertRaises(Refused):
            sync.request(self.folder,req,other)
        self.assertFalse(any(target.iterdir()))
        self.allowed = True
        self.state = sync.request(self.folder,req,other)
        self.assertEqual(self.state["checkout"]["id"],other.token)
        self.assertEqual(self.state["branch"],"feature/test")
        self.assertEqual((target/"hello.md").read_text(),"first")
        self.assertEqual((self.local/"hello.md").read_text(),"uncommitted")
        self.folder = other
        (target/"hello.md").write_text("branch only")
        self.run_sync("commit",files=["hello.md"],message="branch test")
        self.run_sync("push")
        self.assertEqual(self.git(self.remote,"show","feature/test:hello.md"),"branch only")
        self.assertEqual(self.git(self.remote,"show","main:hello.md"),"first")
        with patch.object(sync,"_api") as api:
            self.allowed = False
            with self.assertRaises(Refused):
                self.run_sync("pr",title="Fixture",base="main")
            api.assert_not_called()
            self.allowed = True
            api.return_value = {"object":{"sha":"stale"}}
            with self.assertRaises(Refused):
                self.run_sync("pr",title="Fixture",base="main")
            source = {"object":{"sha":self.state["head"]}}
            base = {"object":{"sha":self.git(self.remote,"rev-parse","main")}}
            api.side_effect = [source,base,source,source]
            with self.assertRaisesRegex(Refused,"branch changed"):
                self.run_sync("pr",title="Fixture",base="main")
            self.assertFalse(any(len(req.args)>1 for req in api.call_args_list))
            self.assertIn("+branch only",self.reviews[-1][1])
            self.assertIn(base["object"]["sha"],self.reviews[-1][1])
            api.side_effect = [source,base,source,base,{"number":123}]
            self.run_sync("pr",title="Fixture",base="main",description="Notes")
            self.assertEqual(self.state["pr"],123)
            api.assert_called_with("repos/example/demo/pulls",dict(title="Fixture",body="Notes",head="feature/test",base="main",draft=True))

    def test_picker(self):
        with patch.object(sync,"_api") as api:
            with self.assertRaises(Refused):
                sync.account(dict(action="github-repos"),lambda *_:False)
            api.assert_not_called()
            api.side_effect = [{"login":"fixture"},[{"full_name":"fixture/demo","private":True}]]
            data = sync.account(dict(action="github-repos"),self.review)
            self.assertEqual(data["repos"],[{"name":"fixture/demo","private":True}])
