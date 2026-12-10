"""Desktop Update always stays in the Workbench header in both layouts."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def verify(browser, base, width, desktop):
    page = browser.new_page(viewport=dict(width=width, height=820), reduced_motion="reduce")
    page.set_default_timeout(2800)
    actions = []

    def route(req):
        url = req.request.url
        if not url.startswith(base + "/"):
            req.abort()
        elif url == base + "/api/relay":
            req.fulfill(json={"runtime": "local", "desktop": desktop, "desktop_updates": desktop, "local_models": []})
        elif url == base + "/api/state":
            req.fulfill(json={"settings": {}, "runs": []})
        elif url == base + "/api/updates":
            actions.append("status")
            req.fulfill(json={"state": "up_to_date", "current_version": "0.3.62", "supported": True})
        elif url == base + "/api/updates/check":
            assert req.request.method == "POST"
            actions.append("check")
            req.fulfill(json={"state": "available", "current_version": "0.3.62",
                              "latest_version": "0.3.63", "supported": True})
        elif "/api/" in url:
            req.fulfill(status=404, json={})
        else:
            req.continue_()

    page.route("**/*", route)
    page.goto(base + "/workbench.html")
    page.wait_for_function("document.querySelector('#runtime-pill').textContent === " +
                           repr("HALO Desktop" if desktop else "Local server"))
    button = page.locator(".halo-header #updates-open")
    if not desktop:
        assert not button.is_visible()
        assert actions == []
        page.close()
        return
    button.filter(has_text="Update").wait_for()
    for view in ("models", "history", "workbench"):
        page.evaluate("(view) => navigate(view)", view)
        assert button.is_visible()
        assert page.evaluate("innerWidth === document.documentElement.scrollWidth")
    button.click()
    page.get_by_role("dialog", name="App updates").locator("#update-status").get_by_text("Up to date").wait_for()
    page.get_by_role("button", name="Check for updates").click()
    page.get_by_role("button", name="Update & restart").wait_for()
    page.get_by_role("button", name="Close updates").click()
    assert button.inner_text() == "Update"
    page.set_viewport_size(dict(width=1280 if width == 320 else 320, height=820))
    assert button.is_visible()
    assert actions == ["status", "check"]
    page.goto(base + "/workbench.html#updates")
    page.get_by_role("button", name="Check for updates").wait_for()
    assert page.locator("#desktop-updates-dialog").evaluate("dialog => dialog.open")
    page.close()


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"])
            for width in (320, 390, 700, 760, 761, 1280):
                for desktop in (True, False):
                    verify(browser, base, width, desktop)
                    print(f"PASS {width}px, desktop={desktop}", flush=True)
            browser.close()
        server.shutdown()
