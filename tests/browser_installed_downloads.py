"""Installer links disappear before JavaScript in the EXE, not on the site."""
import os
import sys
import tempfile
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import Mock, patch

from playwright.sync_api import expect, sync_playwright

from browser_public_release import StaticPageHandler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app

PAGES = ("/", "/guide", "/why-halo", "/account", "/admin", "/workbench")
INSTALLER = 'a[href$="/releases/latest/download/HALO.exe"]'


def verify(browser, server, target, width):
    port = server.server_port
    origin = f"http://127.0.0.1:{port}"
    desktop = target == "desktop"
    with browser.new_context(viewport={"width": width, "height": 900},
                             java_script_enabled=False, reduced_motion="reduce") as context:
        page = context.new_page()
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
        for path in PAGES:
            page.goto(origin + path)
            download = page.locator(INSTALLER)
            assert download.count() >= 1, path
            assert all(download.nth(i).is_visible() != desktop for i in range(download.count())), (target, path, width)
            if path in ("/", "/guide"):
                update = page.get_by_role("link", name="Updates", exact=True)
                assert update.is_visible() == desktop
                if desktop:
                    expect(update).to_have_attribute("href", "/workbench#updates")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (target, path, width)
    if desktop:
        with browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce") as context:
            page = context.new_page()
            page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
            page.goto(origin + "/")
            page.get_by_role("link", name="Updates", exact=True).click()
            expect(page.get_by_role("button", name="Check for updates", exact=True)).to_be_visible()
            page.get_by_role("button", name="Check for updates", exact=True).click()
            expect(page.locator("#update-status")).to_have_text("Up to date")
            assert server.updater.check.call_count == 1
            server.updater.check.reset_mock()
            updater = server.updater
            if width < 500:
                page.get_by_role("button", name="Close settings").click()
                page.get_by_role("button", name="Open Workbench menu").click()
                expect(page.locator(INSTALLER)).to_be_hidden()
            try:
                server.updater = None
                page.goto(origin + "/")
                expect(page.get_by_role("link", name="Updates", exact=True)).to_be_hidden()
                page.goto(origin + "/workbench")
                expect(page.locator("#runtime-pill")).to_have_text("HALO Desktop")
                expect(page.locator("#updates-open")).to_be_hidden()
                expect(page.locator(INSTALLER)).to_be_hidden()
            finally:
                server.updater = updater
    print(f"PASS {target} at {width}px", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, patch.object(app, "DATA", Path(tmp)), patch.object(app, "discover_local_model"), sync_playwright() as p:
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(StaticPageHandler, directory=ROOT / "web")) as hosted, app.create_server(0) as standalone, app.create_server(0) as desktop:
            desktop.desktop = True
            ready = {"state": "up_to_date", "current_version": "0.3.72", "supported": True}
            desktop.updater = Mock()
            desktop.updater.snapshot.return_value = desktop.updater.check.return_value = ready
            targets = [(hosted, "hosted"), (standalone, "standalone"), (desktop, "desktop")]
            for server, _ in targets:
                Thread(target=server.serve_forever, daemon=True).start()
            try:
                with p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"]) as browser:
                    for server, target in targets:
                        for width in (390, 1440):
                            verify(browser, server, target, width)
            finally:
                for server, _ in targets:
                    server.shutdown()
