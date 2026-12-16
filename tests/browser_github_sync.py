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
    page.on("pageerror", lambda error:errors.append(str(error)))
    page.add_init_script("("+FIXTURE+")();")
    def route(r):
        req = r.request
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
        elif "/commits/" in req.url:
            data = {"sha":"a"*40,"commit":{"tree":{"sha":"tree"}}}
        elif "/git/trees/" in req.url:
            data = {"tree":[{"path":"notes.md","mode":"100644","size":7,"sha":"blob"},
                            {"path":".env","mode":"100644","size":7,"sha":"secret"}]}
        elif "/git/blobs/" in req.url:
            data = {"content":base64.b64encode(b"initial").decode()}
        else:
            data = {"default_branch":"main","full_name":"example/demo"}
        r.fulfill(headers=cors,json=data)
    page.route("**/*",route)
    page.goto(origin+"/workbench.html")
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    page.evaluate("""desktop => {
      documentUI("choose-project").hidden=!desktop;
      saveChatProjects([{id:'fixture',name:'Demo',repo:'example/demo',chats:[]}]);
      renderChatSidebar();
    }""",desktop)
    p = page.locator
    p('[aria-label="Project tools: Demo"]').click()
    p('[aria-label="GitHub sync"]').click()
    if desktop:
        p("#sync-connect").click()
        expect(p("#sync-location")).to_contain_text("fixture/demo")
        p("#sync-changes input").check()
        p("#sync-message").fill("Test")
        p("#sync-commit").click()
        expect(p("#sync-status")).to_contain_text("Committed locally")
        assert native[-1]["files"]==["notes.md"] and native[-1]["sync"]=="temporary"
        assert [n["action"] for n in native]==["link","status","commit"]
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
        expect(p("#sync-changes pre")).to_contain_text("modified fixture")
        p("#sync-commit").click()
        p("#sync-push").click()
        page.once("dialog",lambda dialog:dialog.dismiss())
        p("#sync-push").click()
        assert not writes
        p("#sync-push").click()
        page.once("dialog",lambda dialog:dialog.accept())
        p("#sync-push").click()
        expect(p("#sync-status")).to_contain_text("Published")
        assert len(writes)==1
        payload=writes[0]["variables"]["input"]
        assert payload["expectedHeadOid"]=="a"*40 and payload["branch"]["repositoryNameWithOwner"]=="example/demo"
        assert base64.b64decode(payload["fileChanges"]["additions"][0]["contents"])==b"modified fixture"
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
