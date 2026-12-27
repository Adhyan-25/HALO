"""Synthetic GitHub endpoints and native picker. No remote services or real credentials."""
import base64
import os
from functools import partial
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer

from playwright.sync_api import sync_playwright, expect
from browser_workbench_chat import FIXTURE, QuietHandler


def check(browser, origin, desktop):
    page = browser.new_page(viewport={"width":1280,"height":900},reduced_motion="reduce")
    page.set_default_timeout(6000)
    errors, writes, native = [], [], []
    remote_sha, blob = "a"*40, "initial"
    target_sha = "a"*40
    page.on("pageerror", lambda error:errors.append(str(error)))
    page.add_init_script("("+FIXTURE+")();")
    def route(r):
        req = r.request
        if req.url == origin+"/api/github":
            body=req.post_data_json
            if body.get("action")=="start":
                return r.fulfill(json={"code":"TEST-CODE","interval":5})
            if body.get("action")=="poll":
                return r.fulfill(json={"signedIn":True})
            if "page" in body:
                return r.fulfill(json={"repos":[{"name":"example/demo","private":True}]})
            if body["path"]=="/git/refs":
                writes.append(body)
                return r.fulfill(json={"ref":body["body"]["ref"]})
            if body["path"]=="/pulls":
                writes.append(body)
                return r.fulfill(json={"number":42})
            if body["path"].startswith("/commits/"):
                return r.fulfill(json={"sha":target_sha if body["path"].endswith("/main") else "b"*40})
            if body["path"]=="/compare/"+"a"*40+"..."+"b"*40:
                return r.fulfill(json={"files":[{"filename":"notes.md","status":"modified","changes":2,
                                                  "patch":"@@ -1 +1 @@\n-original\n+reviewed"}]})
            return r.abort()
        if req.url == origin+"/api/project-folder":
            body = req.post_data_json
            native.append(body)
            if body["action"]=="link":
                return r.fulfill(json={"name":"demo","path":"fixture/demo","id":"temporary"})
            return r.fulfill(json={"branch":"main","head":"a"*40,"files":["notes.md"],"dirty":True})
        if req.url.startswith(origin+"/"):
            return r.continue_()
        if not req.url.startswith("https://api.github.com/"):
            return r.abort()
        cors = {"Access-Control-Allow-Origin":origin,"Access-Control-Allow-Methods":"GET, POST, OPTIONS",
                "Access-Control-Allow-Headers":"authorization,content-type"}
        if req.method=="OPTIONS":
            return r.fulfill(status=204,headers=cors)
        assert req.headers["authorization"] == "Bearer fixture-token"
        if req.method=="POST":
            assert req.url=="https://api.github.com/graphql"
            writes.append(req.post_data_json)
            data = {"data":{"createCommitOnBranch":{"commit":{"oid":"b"*40}}}}
        elif "/branches?" in req.url:
            data = [{"name":"main"}]
        elif "/commits/" in req.url:
            data = {"sha":remote_sha,"commit":{"tree":{"sha":"tree"}}}
        elif "/git/trees/" in req.url:
            data = {"tree":[{"path":"notes.md","mode":"100644","size":7,"sha":blob},
                            {"path":".env","mode":"100644","size":7,"sha":"secret"}]}
            if blob is None:
                data["tree"].pop(0)
            elif blob == "symlink":
                data["tree"][0]["mode"] = "120000"
        elif "/git/blobs/" in req.url:
            data = {"content":base64.b64encode(blob.encode()).decode()}
        else:
            data = {"default_branch":"main","full_name":"example/demo"}
        r.fulfill(headers=cors,json=data)
    page.route("**/*",route)
    page.goto(origin+"/workbench.html")
    page.wait_for_function("typeof runtimeInfo !== 'undefined' && runtimeInfo.runtime === 'local'",timeout=20000)
    page.evaluate("""desktop => {
      documentUI("choose-project").hidden=!desktop;
      saveChatProjects([{id:'fixture',name:'Demo',repo:'example/demo',chats:[]}]);
      renderChatSidebar();
    }""",desktop)
    p = page.locator
    if not desktop:
        page.evaluate("editChatProject(chatProjects[0])")
        page.get_by_text("Sign in with GitHub",exact=True).click()
        expect(p(".github-account strong")).to_have_text("TEST-CODE")
        p('[aria-label="Choose GitHub repository"]').select_option("example/demo",timeout=12000)
        expect(p('[placeholder="owner/repository"]')).to_have_value("example/demo")
        p(".chat-project-dialog button[type=submit]").click()
    p('[aria-label="Project tools: Demo"]').click()
    p('[aria-label="GitHub sync"]').click()
    if desktop:
        p("#sync-connect").click()
        expect(p("#sync-location")).to_contain_text("fixture/demo")
        p("#sync-changes input").check()
        p("#sync-refresh").click()
        expect(p("#sync-changes input")).to_be_checked()
        p("#sync-message").fill("Test")
        p("#sync-commit").click()
        expect(p("#sync-status")).to_contain_text("Committed locally")
        assert native[-1]["files"]==["notes.md"] and native[-1]["sync"]=="temporary"
        assert [n["action"] for n in native]==["link","status","status","commit"]
        p("#sync-push").click()
        expect(p("#sync-status")).to_contain_text("Pushed")
        assert native[-1]["action"]=="push" and not writes
    else:
        p("#sync-token").fill("fixture-token")
        page.once("dialog",lambda dialog:dialog.accept())
        p("#sync-pull").click()
        expect(p("#sync-location")).to_contain_text("main")
        p("#sync-edit").click()
        p("#ed-list [title='notes.md']").click()
        expect(p("#ed-text")).to_have_value("initial")
        expect(p("#ed-list")).not_to_contain_text(".env")
        p("#ed-text").fill("modified fixture")
        p("#ed-save").click()
        expect(p("#ed-status")).to_contain_text("Staged")
        p("#ed-close").click()
        p("#sync-message").fill("Test")
        p("#sync-commit").click()
        expect(p("#sync-changes .added")).to_contain_text("modified fixture")
        expect(p("#sync-changes .removed")).to_contain_text("initial")
        expect(p("#sync-changes")).to_contain_text("Tests · Not run")
        expect(p("#sync-changes")).to_contain_text("a"*40)
        page.get_by_role("button",name="Back to editing").press("Enter")
        expect(p("#sync-message")).to_have_value("Test")
        p("#sync-commit").click()
        p("#sync-commit").click()
        p("#sync-push").click()
        page.once("dialog",lambda dialog:dialog.dismiss())
        p("#sync-push").click()
        assert not writes
        # A teammate changed another file. Pull should keep our work and invalidate approvals.
        remote_sha = "d"*40
        p("#sync-push").click()
        page.once("dialog",lambda dialog:dialog.accept())
        p("#sync-push").click()
        expect(p("#sync-status")).to_contain_text("branch moved")
        expect(p("#sync-commit")).to_be_disabled()
        assert not writes
        def pull():
            page.once("dialog",lambda dialog:dialog.accept())
            p("#sync-pull").click()
        pull()
        expect(p("#sync-location")).to_contain_text("d"*12)
        expect(p("#sync-push")).to_be_hidden()
        expect(p("#sync-commit")).to_be_enabled()
        p("#sync-edit").click()
        p("#ed-list [title='notes.md']").click()
        expect(p("#ed-text")).to_have_value("modified fixture")
        p("#ed-text").fill("final local")
        p("#ed-save").click()
        expect(p("#ed-status")).to_contain_text("Staged")
        p("#ed-close").click()

        # Both revisions modified the same file. Escape rolls back the pull.
        page.set_viewport_size({"width":360,"height":780})
        conflict = p(".sync-conflicts")
        remote_sha, blob = "e"*40, None
        pull()
        expect(conflict).to_contain_text("Deleted on GitHub")
        conflict.get_by_text("Cancel pull").click()
        expect(conflict).to_have_count(0)
        blob = "symlink"
        pull()
        expect(conflict).to_contain_text("no longer supports text edits")
        expect(conflict.locator("option[value=mine]")).to_have_count(0)
        conflict.get_by_text("Cancel pull").click()
        expect(conflict).to_have_count(0)
        blob = "team edit"
        pull()
        expect(conflict).to_contain_text("team edit")
        expect(conflict).to_contain_text("final local")
        expect(conflict).to_contain_text("initial")
        expect(conflict.get_by_text("Apply pull")).to_be_disabled()
        assert conflict.evaluate("el => el.scrollWidth <= el.clientWidth")
        page.keyboard.press("Escape")
        expect(p("#sync-status")).to_contain_text("Pull cancelled")
        expect(p("#sync-location")).to_contain_text("d"*12)
        assert not writes
        pull()
        conflict.get_by_label("Resolution for notes.md").select_option("merge")
        conflict.get_by_label("Combined text for notes.md").fill("team edit and mine")
        conflict.get_by_text("Apply pull").press("Enter")
        expect(p("#sync-location")).to_contain_text("e"*12)
        expect(p("#sync-message")).to_have_value("Test")
        p("#sync-commit").click()
        expect(p("#sync-changes .removed")).to_contain_text("team edit")
        expect(p("#sync-changes .added")).to_contain_text("team edit and mine")
        p("#sync-commit").click()
        p("#sync-push").click()
        assert not writes
        page.once("dialog",lambda dialog:dialog.accept())
        p("#sync-push").click()
        expect(p("#sync-status")).to_contain_text("Published")
        assert len(writes)==1
        payload=writes[0]["variables"]["input"]
        assert payload["expectedHeadOid"]=="e"*40 and payload["branch"]["repositoryNameWithOwner"]=="example/demo"
        assert base64.b64decode(payload["fileChanges"]["additions"][0]["contents"])==b"team edit and mine"
        p("#sync-token").fill("")
        p("#sync-branches summary").click()
        p("#sync-name").fill("topic/new")
        page.once("dialog",lambda d:d.dismiss())
        p("#sync-branch").click()
        assert len(writes)==1
        page.once("dialog",lambda d:d.accept())
        p("#sync-branch").click()
        expect(p("#sync-location")).to_contain_text("topic/new")
        assert writes[-1]["body"]["sha"]=="b"*40
        p("#sync-request summary").click()
        page.set_viewport_size({"width":390,"height":820})
        p("#sync-title-input").fill("Review")
        p("#sync-pr").click()
        expect(p("#sync-changes")).to_contain_text("+reviewed")
        assert page.evaluate("document.getElementById('github-sync').scrollWidth <= document.getElementById('github-sync').clientWidth")
        p("#sync-title-input").fill("Revised")
        expect(p("#sync-changes")).not_to_contain_text("+reviewed")
        p("#sync-pr").click()
        expect(p("#sync-pr")).to_have_text("Approve draft pull request")
        page.once("dialog",lambda d:d.dismiss())
        p("#sync-pr").click()
        assert len(writes)==2
        p("#sync-pr").click()
        expect(p("#sync-pr")).to_have_text("Approve draft pull request")
        target_sha = "c"*40
        page.once("dialog",lambda d:d.accept())
        p("#sync-pr").click()
        expect(p("#sync-status")).to_contain_text("branch moved")
        assert len(writes)==2
        target_sha = "a"*40
        p("#sync-pr").click()
        expect(p("#sync-pr")).to_have_text("Approve draft pull request")
        page.once("dialog",lambda d:d.accept())
        p("#sync-pr").click()
        expect(p("#sync-link")).to_have_text("Open draft #42")
        assert writes[-1]["body"]["draft"] and len(writes)==3
    p("#sync-close").click()
    expect(p("#sync-token")).to_have_value("")
    assert page.evaluate("!JSON.stringify(localStorage).includes('fixture-token') && !calls.length")
    assert not errors,errors
    page.close()
    print("PASS", "desktop" if desktop else "web","GitHub approval workflow")


if __name__ == "__main__":
    assets=Path(__file__).resolve().parents[1]/"web"
    with ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=assets)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        with pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
            for desktop in (False,True):
                check(browser,f"http://127.0.0.1:{server.server_port}",desktop)
        server.shutdown()
