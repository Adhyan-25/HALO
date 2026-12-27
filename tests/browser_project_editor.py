"""Synthetic Windows Workbench project and browser-only editing."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import sync_playwright, expect
import app
import ram_engine


def screenshot(page, name):
    if os.getenv("HALO_EDITOR_SCREENSHOTS"):
        page.screenshot(path=Path(os.environ["HALO_EDITOR_SCREENSHOTS"]) / (name + ".png"))


def check(browser, server, root, desktop, site):
    server.desktop = desktop
    server.pick_project = lambda: [str(root)]
    reviews = []
    def review(folder, model, action, detail):
        reviews.append(action)
        return action != "Save index.html" or reviews.count(action) > 1
    server.review_project = review
    origin = f"http://127.0.0.1:{server.server_port}"
    page = browser.new_page(viewport=dict(width=1370 if desktop else 390,height=840))
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith((origin+"/",site+"/")) else r.abort())
    page.goto(origin+"/workbench")
    p = page.locator
    try:
        expect(p("#goal")).to_be_visible()
        if desktop:
            expect(p("#choose-project")).not_to_have_attribute("hidden", "")
        history = page.evaluate("runs.length")
        p("#goal").fill("Keep this draft")
        p("#composer-tools summary").click()
        p("#open-editor").click()
        expect(p("#project-editor")).to_be_visible()
        if not desktop:
            expect(p("#ed-terminal")).to_be_hidden()
            p("#ed-input").set_input_files(str(root/"index.html"))
        else:
            expect(p("#ed-list")).not_to_contain_text(".env")
            p("#ed-list [title='src/']").click()
            p("#ed-list [title='src/test.js']").click()
            p("#ed-up").click()
            p("#ed-list [title='index.html']").click()
        expect(p("#ed-text")).to_have_value("<h1>Welcome</h1>")
        p("#ed-text").fill("<p>line</p>\n"*100)
        p("#ed-text").evaluate("e=>e.scrollTop=e.scrollHeight")
        expect(p("#ed-colors")).to_be_visible()
        assert page.evaluate("""()=>{const area=document.querySelector('#ed-text'), colors=document.querySelector('#ed-colors');
            return colors.clientHeight===area.clientHeight && colors.scrollHeight===area.scrollHeight}""")
        p("#ed-text").fill("<h1>New page</h1>\n<script>parent.document.title='Unsafe'</script>")
        p("#ed-changes").click()
        expect(p("#ed-diff .removed")).to_contain_text("Welcome")
        expect(p("#ed-diff .added")).to_contain_text("New page")
        p("#ed-code").click()
        p("#ed-text").press("Control+f")
        p("#ed-query").fill("New page")
        p("#ed-query").press("Enter")
        assert p("#ed-text").evaluate("e=>e.value.slice(e.selectionStart,e.selectionEnd)") == "New page"
        before_search = reviews.copy()
        p("#ed-everywhere").click()
        expect(p("#ed-summary")).to_have_text("1 result in 1 tab")
        p("#ed-term").fill("NEW PAGE")
        p("#ed-case").click()
        expect(p("#ed-summary")).to_contain_text("No matches")
        p("#ed-case").click()
        p("#ed-term").fill("<script>")
        expect(p("#ed-hits mark")).to_have_text("<script>")
        assert not p("#ed-hits script").count()
        p("#ed-term").press("ArrowDown")
        page.keyboard.press("Enter")
        expect(p("#ed-position")).to_contain_text("Ln 2, Col 1")
        p("#ed-text").press("Control+g")
        p("#ed-term").fill(":999")
        expect(p("#ed-summary")).to_contain_text("No matches")
        p("#ed-term").fill(":1")
        p("#ed-term").press("Enter")
        expect(p("#ed-position")).to_contain_text("Ln 1, Col 1")
        if desktop:
            p("#ed-text").press("Control+Shift+f")
            p("#ed-term").fill("console.log(")
            p("#ed-term").press("Enter")
            expect(p("#ed-path")).to_have_text("src/test.js")
            p("#ed-text").press("Control+p")
            p("#ed-term").fill("index.html:2")
            p("#ed-term").press("Enter")
            expect(p("#ed-path")).to_have_text("index.html")
            expect(p("#ed-position")).to_contain_text("Ln 2, Col 1")
        p("#ed-text").press("Control+Shift+f")
        page.keyboard.press("Escape")
        expect(p("#ed-jump")).to_be_hidden()
        expect(p("#ed-hits")).to_be_empty()
        expect(p("#project-editor")).to_be_visible()
        assert reviews == before_search
        p("#ed-preview").click()
        frame = page.frame_locator("#ed-frame iframe")
        expect(frame.locator("h1")).to_have_text("New page")
        expect(frame.locator("script")).to_have_count(0)
        assert page.title() != "Unsafe"
        if desktop:
            p("#ed-text").fill("<!doctype html>\n<html>\n  <body>\n    <h1>New page</h1>\n  </body>\n</html>")
            p("#ed-save").click()
            expect(p("#ed-status")).to_contain_text("declined")
            assert (root/"index.html").read_text() == "<h1>Welcome</h1>"
            p("#ed-text").press("Control+s")
            expect(p("#ed-status")).to_contain_text("Saved index.html")
            assert "New page" in (root/"index.html").read_text()
            p("#ed-terminal").click()
            p("#ed-command").select_option("node --version")
            p("#ed-submit").click()
            expect(p("#ed-exit")).to_have_text("Exit 0")
            expect(p("#ed-output")).to_contain_text("v")
            expect(frame.locator("h1")).to_have_text("New page")
            screenshot(page, "editor-preview")
            p("#ed-url").fill("https://example.com")
            p("#ed-go").click()
            expect(p("#ed-status")).to_contain_text("local site")
            p("#ed-url").fill(site)
            p("#ed-go").click()
            expect(frame.locator("h1")).to_have_text("Running")
            p("#ed-preview").click()
            p("#ed-command").select_option("node --test")
            p("#ed-submit").click()
            expect(p("#ed-output")).to_contain_text("HALO streaming")
            p("#ed-stop").click()
            expect(p("#ed-output")).to_contain_text("Command stopped.")
            page.wait_for_timeout(1200)
            p("#ed-new").click()
            p("#ed-name").fill("note.md")
            p("#ed-create button").first.click()
            p("#ed-text").fill("# Notes")
            p("#ed-save").click()
            expect(p("#ed-status")).to_contain_text("Saved note.md")
            assert (root/"note.md").read_text() == "# Notes"
            (root/"note.md").write_text("Updated elsewhere")
            p("#ed-text").fill("# Changes")
            p("#ed-save").click()
            expect(p("#ed-status")).to_contain_text("changed on disk")
            assert (root/"note.md").read_text() == "Updated elsewhere"
            p("#ed-download").click()
            p("#ed-name").fill("backup.md")
            p("#ed-create button").first.click()
            p("#ed-save").click()
            expect(p("#ed-status")).to_contain_text("Saved backup.md")
            assert (root/"backup.md").read_text() == "# Changes"
        else:
            screenshot(page,"editor-mobile")
            p("#ed-preview").click()
            with page.expect_download() as download:
                p("#ed-download").click()
            assert "New page" in Path(download.value.path()).read_text()
            assert not reviews
        p("#ed-close").click()
        p("#ed-keep").click()
        p("#ed-back").click()
        p("#ed-discard").click()
        expect(p("#project-editor")).to_be_hidden()
        expect(p("#goal")).to_have_value("Keep this draft")
        assert page.evaluate("runs.length") == history
        if desktop:
            p("#remove-project").click()
        else:
            p("#workbench-menu-open").click()
            page.evaluate("""async () => {
              const root = await navigator.storage.getDirectory();
              const folder = await root.getDirectoryHandle("Example",{create:true});
              window.showDirectoryPicker = async () => folder;
              window.showSaveFilePicker = async opts => folder.getFileHandle(opts.suggestedName,{create:true});
            }""")
        page.get_by_role("button",name="New project",exact=True).click()
        p(".chat-project-dialog input").first.fill("Example")
        p(".chat-project-dialog .project-github summary").click()
        p(".chat-project-dialog input").last.fill("example/demo")
        p(".chat-project-dialog button[type=submit]").click()
        tools = page.get_by_role("button",name="Project tools: Example")
        tools.click()
        expect(p(".sidebar-project-menu a")).to_have_attribute("href","https://github.com/example/demo")
        p(".sidebar-project-menu [aria-label='New file']").click()
        expect(p("#ed-name")).to_be_visible()
        p("#ed-name").fill("project-note.md")
        p("#ed-create button").first.click()
        p("#ed-text").fill("Local fixture")
        p("#ed-save").click()
        expect(p("#ed-status")).to_contain_text("Saved project-note.md")
        if desktop:
            assert (root/"project-note.md").read_text() == "Local fixture"
            assert "Create project-note.md" in reviews
        else:
            assert page.evaluate("""async () => {
              const dir = await window.showDirectoryPicker();
              const h = await dir.getFileHandle("project-note.md");
              const value = await (await h.getFile()).text();
              const writer = await h.createWritable();
              await writer.write("External change");
              await writer.close();
              return value;
            }""") == "Local fixture"
            p("#ed-text").fill("Do not overwrite")
            p("#ed-save").click()
            expect(p("#ed-status")).to_contain_text("file changed")
        p("#ed-close").click()
        if not desktop:
            p("#ed-discard").click()
            p("#workbench-menu-open").click()
        tools.click()
        expect(p(".linked-folder")).to_have_count(1)
        assert page.evaluate("!localStorage.getItem(CHAT_PROJECTS_KEY).includes('Local fixture')")
        assert not errors, errors
        print("PASS", "Windows" if desktop else "web", reviews)
    except Exception:
        print(errors, p("body").inner_text()[-950:])
        screenshot(page,"editor-failure")
        raise
    finally:
        page.close()


if __name__ == "__main__":
    config = dict(local_model="",local_models=[],local_model_versions={})
    with TemporaryDirectory() as tmp, patch.object(app,"DATA",Path(tmp)), patch.object(app,"settings",return_value=config), \
         patch.object(app,"discover_local_model",return_value=None), patch.object(app.Handler,"log_message"), \
         patch.dict(os.environ,{"HALO_PI_DOCUMENT_PREVIEW":"1"}), patch.object(ram_engine,"engine",None), \
         app.create_server(0) as server, sync_playwright() as pw:
        root = Path(tmp)/"example"
        root.mkdir()
        (root/"src").mkdir()
        (root/"src"/"test.js").write_text("console.log('HALO streaming');setTimeout(()=>{},18000)")
        (root/".env").write_text("excluded")
        (root/"index.html").write_text("<h1>Welcome</h1>")
        site = Path(tmp)/"site"
        site.mkdir()
        (site/"index.html").write_text("<h1>Running</h1>")
        with ThreadingHTTPServer(("127.0.0.1",0), partial(SimpleHTTPRequestHandler,directory=site)) as preview:
            for host in (server,preview):
                Thread(target=host.serve_forever,daemon=True).start()
            browser = pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            try:
                for desktop in (False, True):
                    check(browser,server,root,desktop,f"http://127.0.0.1:{preview.server_port}")
            finally:
                browser.close()
                preview.shutdown()
                server.shutdown()
