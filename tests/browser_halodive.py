"""Exercise the Halodive picker using a synthetic native response."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from playwright.sync_api import sync_playwright
from browser_workbench_chat_privacy import app, fake_relay, SETTINGS


def verify(browser, base, server):
    page = browser.new_page(viewport={"width": 1040, "height": 800})
    page.set_default_timeout(10000)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    server.halodive = lambda: "the solar system"
    for desktop in (False, True):
        server.desktop = desktop
        with page.expect_response(base + "/api/relay"):
            page.goto(base + "/workbench")
        tools = page.locator("#composer-tools summary")
        tools.click()
        item = page.locator("#halodive-open")
        if not desktop:
            assert item.is_hidden()
            continue
        item.wait_for()
        goal = page.locator("#goal")
        tools.click()
        goal.fill("Tell me about")
        tools.click()
        item.click()
        page.wait_for_function('document.querySelector("#goal").value === "Tell me about the solar system"')
        assert goal.input_value() == "Tell me about the solar system"
        server.halodive = lambda: ""
        tools.click()
        with page.expect_response(base + "/api/halodive"):
            item.click()
        page.wait_for_function('!document.querySelector("#halodive-open").disabled')
        assert goal.input_value() == "Tell me about the solar system"
        assert not page.locator("#composer-tools").evaluate("node => node.open")
    print("PASS desktop visibility, append without submit, cancel preserves draft")
    page.close()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="halo-assistant-copy-") as directory, \
        patch.object(app, "DATA", Path(directory)), patch.object(app, "discover_local_model"), \
        patch.object(app, "settings", return_value=SETTINGS), patch.object(app, "server_providers", return_value={}), \
        patch.object(app, "relay_stage", side_effect=fake_relay), patch.object(app.Handler, "log_message"):
        with app.create_server(0) as server, sync_playwright() as playwright:
            Thread(target=server.serve_forever, daemon=True).start()
            browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            try:
                verify(browser, f"http://127.0.0.1:{server.server_port}", server)
            finally:
                browser.close()
                server.shutdown()
