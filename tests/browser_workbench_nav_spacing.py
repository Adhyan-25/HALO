"""Geometry check for the desktop Workbench header and unchanged mobile drawer."""
import os
import sys
import tempfile
from pathlib import Path
from threading import Thread
from unittest.mock import Mock, patch

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app


def verify(browser, server, width, desktop):
    server.desktop = desktop
    server.updater = None
    if desktop:
        server.updater = Mock()
        server.updater.snapshot.return_value = {"state": "up_to_date", "current_version": "0.3.72", "supported": True}
    origin = f"http://127.0.0.1:{server.server_port}"
    with browser.new_context(viewport={"width": width, "height": 880}, reduced_motion="reduce") as context:
        page = context.new_page()
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
        page.goto(origin + "/workbench")
        expect(page.locator("#runtime-pill")).to_have_text("HALO Desktop" if desktop else "Local server")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        expect(page.locator(".halo-header .halo-nav-brand")).to_have_count(0)
        sidebar = page.get_by_role("button", name="Toggle chats sidebar", include_hidden=True)
        if width < 761:
            button = page.get_by_role("button", name="Open Workbench menu")
            expect(button).to_be_visible()
            expect(page.locator(".workbench-mobile-title")).to_be_visible()
            expect(sidebar).to_be_hidden()
            expect(page.locator(".halo-header .halo-nav > nav")).to_have_count(0)
            button.click()
            drawer = page.locator("#workbench-menu")
            expect(drawer).to_be_visible()
            expect(drawer.get_by_role("link", name="Home", exact=True)).to_have_attribute("href", "/")
            expect(drawer.get_by_role("link", name="Models", exact=True)).to_be_visible()
        else:
            expect(sidebar).to_be_visible()
            boxes = page.evaluate("""() => {
              const bounds = selector => {
                const {left, right, top, bottom} = document.querySelector(selector).getBoundingClientRect();
                return {left, right, top, bottom};
              };
              return {toggle: bounds("#chat-sidebar-toggle"), first: bounds(".halo-nav > .nav > a:first-child"),
                      actions: bounds(".halo-nav-actions")};
            }""")
            gap = boxes["first"]["left"] - boxes["toggle"]["right"]
            assert 12 <= boxes["toggle"]["left"] <= 20, (width, desktop, boxes)
            assert 12 <= gap <= 28, (width, desktop, gap)
            assert width - boxes["actions"]["right"] <= 20, (width, desktop, boxes)
            assert boxes["first"]["top"] < boxes["actions"]["bottom"]
            assert boxes["first"]["bottom"] > boxes["actions"]["top"]
            expect(page.locator(".halo-header").get_by_role("link", name="Home", exact=True)).to_have_attribute("href", "/")
            sidebar.focus()
            sidebar.press("Enter")
            expect(page.locator("#chat-sidebar")).to_be_hidden()
            expect(sidebar).to_have_attribute("aria-expanded", "false")
            sidebar.press("Enter")
            expect(page.locator("#chat-sidebar")).to_be_visible()
            expect(sidebar).to_have_attribute("aria-expanded", "true")
            if os.getenv("HALO_NAV_SCREENSHOTS") and desktop:
                page.locator(".halo-header").screenshot(path=f"/tmp/halo-workbench-nav-{width}.png")
        page.goto(origin + "/")
        expect(page.get_by_role("link", name="HALO home")).to_be_visible()
        print(f"PASS {width}px desktop={desktop}", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, patch.object(app, "DATA", Path(tmp)), patch.object(app, "discover_local_model"), sync_playwright() as p:
        with app.create_server(0) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                with p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"]) as browser:
                    for desktop in (False, True):
                        for width in (390, 761, 1280, 1920):
                            verify(browser, server, width, desktop)
            finally:
                server.shutdown()
