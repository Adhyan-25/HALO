"""Optional Chromium integration: offline controller and loopback-only Projects."""
import csv
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
import projects


def verify(browser, base, width, theme):
    page = browser.new_page(viewport={"width": width, "height": 820},
                            has_touch=width < 500, color_scheme=theme,
                            reduced_motion="reduce")
    page.add_init_script(f"try {{ localStorage.setItem('halo-theme', '{theme}'); }} catch {{}}")
    failures, file_requests, api_requests = [], [], []
    page.on("pageerror", lambda error: failures.append(str(error)))

    def route(req):
        url = req.request.url
        if "/api/" in url:
            api_requests.append(url)
        if not url.startswith(base + "/"):
            req.abort()
        elif url == base + "/api/relay":
            assert req.request.method == "GET"
            req.fulfill(json={"runtime": "local", "local_models": []})
        elif url.startswith(base + "/api/projects"):
            assert req.request.method == "GET"
            file_requests.append(url)
            req.continue_()
        elif url == base + "/api/state":
            req.fulfill(json={"settings": {}, "runs": []})
        elif "/api/" in url:
            req.fulfill(status=404, json={})
        else:
            req.continue_()

    page.route("**/*", route)
    page.goto(base + "/workbench")
    page.get_by_role("button", name="Add models", exact=True).click()
    page.evaluate("""() => {
      providerKeyStore.set("gemini", "fixture-only");
      routingPool["gemini:gemini-2.5-flash-lite"] = { enabled: true };
    }""")
    page.get_by_text("Developer diagnostics", exact=True).click()
    page.get_by_role("link", name="Check harness compatibility").click()
    expect(page.locator("#harness-connection")).to_have_text("Configured")
    assert page.locator("html").get_attribute("data-theme") == theme
    for selector in ("#harness-model-select", "#harness-fixture-choice", "#harness-controller-style"):
        field = page.locator(selector)
        assert field.bounding_box()["height"] >= 44, selector
        assert field.evaluate("el => parseFloat(getComputedStyle(el).borderRadius) >= 8"), selector
        assert field.evaluate("el => getComputedStyle(el).appearance === 'auto'"), selector
        field.focus()
        assert field.evaluate("el => getComputedStyle(el).outlineStyle === 'solid'"), selector
    for field, action in (("#harness-fixture-choice", "#harness-fixture button"),
                          ("#harness-controller-style", "#harness-controller-run")):
        f, a = page.locator(field).bounding_box(), page.locator(action).bounding_box()
        if width < 500:
            assert abs(f["x"] - a["x"]) < 1 and abs(f["width"] - a["width"]) < 1
            assert a["y"] >= f["y"] + f["height"]
        else:
            assert abs(f["y"] + f["height"] - a["y"] - a["height"]) < 1
            assert a["x"] > f["x"] + f["width"]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    expect(page.locator("#harness-contract")).to_have_text("Not tested")
    assert page.evaluate("""() => !sessionStorage.getItem('halo.harness.entries.v1').includes('fixture-only')""")
    page.get_by_role("button", name="Check sample").click()
    expect(page.locator("#harness-fixture-result")).to_contain_text("not a model")
    apis_before = len(api_requests)
    page.get_by_text("Check a reply from another model", exact=True).press("Enter")
    reply = page.get_by_label("Model reply")
    reply.fill('{"answer":"blue","handoff":"Offline-only sample."}')
    page.get_by_role("button", name="Check reply offline").click()
    expect(page.locator("#harness-manual-result")).to_have_text("Format passed. Answer matches the sample.")
    reply.fill('{"answer":"green","handoff":"Different."}')
    expect(page.locator("#harness-manual-result")).to_be_empty()
    page.get_by_role("button", name="Check reply offline").click()
    expect(page.locator("#harness-manual-result")).to_have_text("Format passed. Answer does not match the sample.")
    reply.fill('plain text')
    page.get_by_role("button", name="Check reply offline").click()
    expect(page.locator("#harness-manual-result")).to_contain_text("Format failed")
    assert len(api_requests) == apis_before
    expect(page.locator("#harness-contract")).to_have_text("Not tested")
    assert page.evaluate("!sessionStorage.getItem('halo.harness.entries.v1').includes('Offline-only sample')")
    page.get_by_role("button", name="Run offline example").click()
    expect(page.locator("#harness-controller-result")).to_contain_text(
        "Search → Read attendance → Answer")
    apis_before_replay = len(api_requests)
    page.get_by_text("Check a pasted tool sequence", exact=True).press("Enter")
    replay = page.get_by_label("JSON tool sequence")
    run = page.get_by_role("button", name="Replay tool sequence offline")
    replay.fill('[{"type":"search","query":"opening"},{"type":"read","id":"desk-hours"},{"type":"answer","text":"9:00 AM","citations":["desk-hours"]}]')
    run.click()
    expect(page.locator("#harness-action-result")).to_have_text("Tool sequence passed. Answer matches the sample.")
    replay.fill('[{"type":"search","query":"opening"},{"type":"read","id":"desk-hours"},{"type":"answer","text":"8:00 AM","citations":["desk-hours"]}]')
    expect(page.locator("#harness-action-result")).to_be_empty()
    run.click()
    expect(page.locator("#harness-action-result")).to_have_text("Tool sequence passed. Answer does not match the sample.")
    replay.fill('[{"type":"search","query":"opening"},{"type":"read","id":"unopened"},{"type":"answer","text":"9:00 AM","citations":["unopened"]}]')
    run.click()
    expect(page.locator("#harness-action-result")).to_contain_text("Tool sequence failed.")
    assert len(api_requests) == apis_before_replay
    expect(page.locator("#harness-contract")).to_have_text("Not tested")
    assert page.evaluate("!sessionStorage.getItem('halo.harness.entries.v1').includes('desk-hours')")
    page.get_by_text("Try your own text offline", exact=True).click()
    page.get_by_label("Sample text").fill("Classes meet on Monday.\nAttendance is 75%.")
    page.get_by_label("Keyword or phrase").fill("attendance")
    page.get_by_role("button", name="Run offline lookup").click()
    expect(page.locator("#harness-document-evidence")).to_have_text("Attendance is 75%.")
    expect(page.locator("#harness-document-status")).to_have_text("Search → Read → Quote (passage 2)")
    benchmark = page.get_by_role("heading", name="Routing benchmark").locator("..")
    expect(benchmark.get_by_text("Synthetic replay.", exact=True)).to_be_visible()
    expect(benchmark.get_by_role("row", name="Cloud calls 4 13")).to_be_visible()
    expect(benchmark.get_by_role("row", name="Exact citations 7/10 9/10")).to_be_visible()
    api_before_download = list(api_requests)
    with page.expect_download() as event:
        benchmark.get_by_role("link", name="Download synthetic results (CSV)").click()
    download = event.value
    assert download.suggested_filename == "halo-synthetic-routing-benchmark.csv"
    with download.path().open(encoding="utf-8", newline="") as file:
        exported = list(csv.DictReader(file))
    assert len(exported) == 10 and all(row["evidence"] == "synthetic_replay" for row in exported)
    assert api_requests == api_before_download

    api_before = len(api_requests)
    page.get_by_label("Cloud call limit", exact=True).fill("0")
    page.get_by_role("button", name="Compare policies offline").click()
    expect(page.get_by_role("row", name="Completed tasks 8 0")).to_be_visible()
    expect(page.get_by_role("row", name="Stopped at limit 4 12")).to_be_visible()
    expect(page.locator("#harness-what-if-status")).to_contain_text("No requests were sent")
    assert len(api_requests) == api_before
    page.get_by_label("Cloud call limit", exact=True).fill("8")
    expect(page.locator("#harness-what-if-results")).to_be_hidden()
    assert not file_requests
    expect(page.locator("#harness-contract")).to_have_text("Not tested")
    page.get_by_role("button", name="Load approved folders").click()
    if not projects.supported():
        expect(page.locator("#harness-project-status")).to_contain_text("Project folder")
        assert len(file_requests) == 1 and not failures
        page.close()
        return
    page.get_by_role("button", name="example-project", exact=True).click()
    search = page.get_by_role("searchbox", name="Filter filenames")
    expect(search).to_be_visible(timeout=3000)
    expect(page.locator("#harness-project-count")).to_have_text("2 of 2 files shown.")
    assert len(file_requests) == 2
    search.fill("NO MATCH")
    expect(page.locator("#harness-project-count")).to_have_text("No matching files.")
    expect(page.get_by_role("button", name="example.txt", exact=True)).to_be_hidden()
    search.fill(" EXAMPLE ")
    expect(page.locator("#harness-project-count")).to_have_text("1 of 2 files shown.")
    expect(page.get_by_role("button", name="notes.md", exact=True)).to_be_hidden()
    assert len(file_requests) == 2
    page.get_by_role("button", name="example.txt", exact=True).press("Enter")
    expect(page.locator(".project-preview-title")).to_have_text("Preview: example.txt")
    expect(page.locator("#harness-project-browser pre")).to_have_text("A local fixture.")
    expect(page.locator("#harness-project-status")).to_contain_text("No content sent")
    assert len(file_requests) == 3
    assert page.evaluate("innerWidth === document.documentElement.scrollWidth")
    assert not failures, failures
    page.close()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        project = Path(directory) / "example-project"
        project.mkdir()
        (project / "notes.md").write_text("Another fixture.", encoding="utf-8")
        (project / "example.txt").write_text("A local fixture.", encoding="utf-8")
        app.DATA = Path(directory) / "halo-data"
        with app.create_server(0, project_roots=[str(project)] if projects.supported() else []) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"])
                for width, theme in [(320, "light"), (390, "dark"), (1280, "light")]:
                    verify(browser, f"http://127.0.0.1:{server.server_port}", width, theme)
                    print(f"PASS offline harness and platform project controls at {width}px in {theme}", flush=True)
                browser.close()
            server.shutdown()
