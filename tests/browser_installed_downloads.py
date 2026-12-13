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
INSTALLER = 'a[href$="/releases/latest/download/HALO-Setup.exe"]'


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
            if path in ("/", "/guide", "/why-halo", "/account", "/admin"):
                update = page.get_by_role("button", name="Update", exact=True)
                assert update.is_visible() == desktop, (target, path, width)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (target, path, width)
    if desktop:
        with browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce") as context:
            page = context.new_page()
            page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
            for path in PAGES + ("/plan-comparison.html", "/effort.html", "/harness.html"):
                page.goto(origin + path)
                update = page.get_by_role("button", name="Update", exact=True)
                expect(update).to_be_visible()
                update.focus()
                page.keyboard.press("Enter")
                dialog = page.get_by_role("dialog", name="App updates")
                expect(dialog).to_be_visible()
                expect(dialog.locator("#update-status")).to_have_text("Up to date")
                assert page.url == origin + path
                expect(dialog.get_by_role("button", name="Close updates")).to_be_focused()
                page.keyboard.press("Escape")
                expect(dialog).to_be_hidden()
                expect(update).to_be_focused()
                update.click()
                checked = server.updater.check.call_count
                with page.expect_response(lambda response: response.url == origin + "/api/updates/check"):
                    dialog.get_by_role("button", name="Check for updates", exact=True).click()
                expect(dialog.locator("#update-status")).to_have_text("Up to date")
                assert server.updater.check.call_count == checked + 1
                expect(update).to_have_text("Update")
                dialog.get_by_role("button", name="Close updates").click()
                assert page.url == origin + path
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            assert server.updater.check.call_count == len(PAGES) + 3
            assert server.updater.install.call_count == 0
            server.updater.check.reset_mock()
            updater = server.updater
            available = dict(updater.snapshot.return_value, state="available", latest_version="0.3.99")
            installing = dict(available, state="installing")
            ready = updater.snapshot.return_value
            updater.check.return_value = available
            page.goto(origin + "/guide#updates")
            expect(page.locator("#desktop-updates-dialog")).to_have_count(1)
            expect(page.get_by_role("dialog", name="App updates")).to_be_hidden()
            page.get_by_role("button", name="Update", exact=True).click()
            page.get_by_role("button", name="Check for updates").click()
            install = page.get_by_role("button", name="Update & restart")
            expect(install).to_be_visible()
            with app.RUN_LOCK:
                with page.expect_response(lambda res: res.url == origin + "/api/updates/install") as blocked:
                    install.click()
                assert blocked.value.status == 409
                expect(page.locator("#update-detail")).to_contain_text("Wait for the current task")
                assert updater.install.call_count == 0
            updater.install.return_value = installing
            updater.snapshot.return_value = installing
            install.click()
            expect(page.locator("#update-status")).to_contain_text("Restarting HALO")
            assert updater.install.call_count == 1
            updater.install.reset_mock()
            updater.check.reset_mock()
            updater.snapshot.return_value = updater.check.return_value = ready
            try:
                server.updater = None
                page.goto(origin + "/")
                expect(page.get_by_role("button", name="Update", exact=True)).to_be_hidden()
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
