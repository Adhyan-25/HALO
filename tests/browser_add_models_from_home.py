"""Home navigation to model setup, with no live calls or downloads."""
import os
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from browser_public_release import StaticPageHandler


def check(browser, base, width, desktop):
    page = browser.new_page(viewport={"width": width, "height": 830},
                            is_mobile=width < 500, has_touch=width < 500,
                            reduced_motion="reduce")
    page.set_default_timeout(4500)
    scans = []
    unexpected_posts = []

    def route(r):
        path = urlsplit(r.request.url).path
        if not r.request.url.startswith(base + "/"):
            return r.abort()
        if path == "/api/desktop-hardware":
            assert r.request.method == "POST"
            scans.append(path)
            return r.fulfill(json={"hardware": {"cpu": "Fixture CPU", "ram_gb": 8, "gpu": None}})
        if path == "/api/ram-engine" and desktop and r.request.post_data_json == {"action": "team-files"}:
            return r.fulfill(json={"state": "team-files", "files": []})
        if path == "/api/ram-engine" and desktop and r.request.post_data_json == {"action": "status"}:
            assert r.request.method == "POST" and r.request.headers["x-halo-setup"] == "1"
            return r.fulfill(json={"state": "off", "ssd": True, "files": []})
        if r.request.method != "GET":
            unexpected_posts.append(path)
            return r.abort()
        if path == "/api/relay":
            return r.fulfill(json={"runtime": "local" if desktop else "hosted",
                                   "desktop": desktop, "local_models": []})
        if path == "/api/local-models/setup":
            return r.fulfill(json={"running": False, "installed": False, "models": [],
                                   "free_bytes": 10_000_000_000, "pull": {"state": "idle"}})
        if path.startswith("/api/"):
            return r.fulfill(status=503, json={})
        return r.continue_()

    page.route("**/*", route)
    page.goto(base + "/")
    expect(page.locator("#home-workbench")).to_be_visible()
    link = page.locator("#home-workbench")
    expect(link).to_be_in_viewport()
    assert not link.evaluate("el => el.classList.contains('button')")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    link.press("Enter")
    expect(page).to_have_url(base + "/workbench")
    page.wait_for_function("window.haloReady", timeout=20000)
    page.locator("#primary-trigger").click()
    page.locator("#browse-models").click()
    expect(page).to_have_url(base + "/workbench#models")
    expect(page.get_by_role("heading", name="Add models", exact=True)).to_be_visible()
    if desktop:
        expect(page.locator("#ram-ssd")).to_be_visible()
        assert page.locator("#library-download").bounding_box()["y"] < page.locator("#ram-engine").bounding_box()["y"]
    access = page.get_by_role("combobox", name="Model type", exact=True)
    expect(access).to_be_visible()
    for option in ("Local models", "Free cloud", "Paid cloud", "All models"):
        access.select_option(label=option)
    expect(page.get_by_text("More filters and catalogue tools", exact=True)).to_be_visible()
    assert scans == []
    page.get_by_text("Local model fit", exact=True).click()
    scan = page.get_by_role("button", name="Scan this PC", exact=True)
    if desktop:
        expect(scan).to_be_visible()
        scan.press("Enter")
        expect(page.get_by_text("Get Ollama for Windows", exact=True)).to_be_visible()
        assert len(scans) == 1
    else:
        expect(scan).to_be_hidden()
        assert scans == []
    assert not unexpected_posts
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    page.close()
    print(f"PASS {width}px: Home Add models, filters, scan boundary (desktop={desktop})")


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(StaticPageHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as p, p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
            for width, desktop in ((320, False), (390, True), (768, False), (1440, True)):
                check(browser, f"http://127.0.0.1:{server.server_port}", width, desktop)
        server.shutdown()
