"""Copy a synthetic provider key through Chromium's browser clipboard."""
import os
from time import sleep
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from browser_public_release import StaticPageHandler

KEY = "SYNTHETIC_BROWSER_OPENROUTER_KEY_1234"
PASSWORD = "fixture-current-password"


def verify(browser, origin, width, allowed, denied=False):
    with browser.new_context(viewport={"width": width, "height": 840},
                             permissions=["clipboard-read", "clipboard-write"]) as context:
        page = context.new_page()
        vault_calls = []

        def serve(route):
            req = route.request
            if not req.url.startswith(origin + "/"):
                return route.abort()
            if req.url.endswith("/api/admin"):
                return route.fulfill(status=403, json={})
            if req.url.endswith("/api/account"):
                if req.method == "GET":
                    return route.fulfill(json={"state": "available"})
                assert req.post_data_json == {"action": "session"}
                return route.fulfill(json={"state": "signed-in", "account": {
                    "email": "owner@example.test", "display_name": "Synthetic Owner"},
                    "provider_key_sync": True, "provider_key_copy": allowed, "can_delete": True})
            if req.url.endswith("/api/vault"):
                vault_calls.append(req.method)
                if req.method == "GET":
                    return route.fulfill(json={"connections": [{"provider": "openrouter", "masked": "••••1234"}]})
                payload = req.post_data_json
                assert set(payload) == {"action", "provider", "password"}
                assert payload["action"] == "copy" and payload["provider"] == "openrouter"
                headers = {"Cache-Control": "private, no-store"}
                if denied:
                    sleep(.35)
                    # The denied write aborts this delayed request, before any response exposes the key.
                    return route.abort()
                if payload["password"] != PASSWORD:
                    return route.fulfill(status=403, headers=headers, json={"error": "Password confirmation failed."})
                return route.fulfill(headers=headers, json={"api_key": KEY})
            return route.continue_()

        page.route("**/*", serve)
        page.goto(origin + "/account")
        expect(page.get_by_role("heading", name="Account settings")).to_be_visible()
        copy = page.get_by_role("button", name="Copy a saved key", exact=True)
        if not allowed:
            expect(copy).to_have_count(0)
            assert not vault_calls
            return
        page.evaluate("navigator.clipboard.writeText('fixture clipboard starting value')")
        copy.click()
        expect(page.get_by_role("heading", name="Saved connections")).to_be_visible()
        assert vault_calls == ["GET"]
        action = page.get_by_role("button", name="Copy OpenRouter key", exact=True)
        action.focus()
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name="Copy OpenRouter key")).to_be_visible()
        assert vault_calls == ["GET"]
        if denied:
            page.evaluate("""() => {
                navigator.clipboard.write = () => new Promise((resolve, reject) => {
                    setTimeout(() => reject(new DOMException('Fixture denial', 'NotAllowedError')), 80);
                });
            }""")
            page.get_by_label("Password", exact=True).fill(PASSWORD)
            with page.expect_event("requestfailed", predicate=lambda req: req.url.endswith("/api/vault")) as failed:
                page.get_by_role("button", name="Confirm password and copy").click()
            assert failed.value.failure == "net::ERR_ABORTED"
            expect(page.get_by_text("Clipboard access was blocked. The key was not copied.", exact=True)).to_be_visible()
            expect(page.get_by_label("Password", exact=True)).to_have_value("")
            assert page.evaluate("navigator.clipboard.readText()") == "fixture clipboard starting value"
            assert KEY not in page.content()
            page.get_by_label("Password", exact=True).fill(PASSWORD)
            page.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide'))")
            expect(page.get_by_label("Password", exact=True)).to_have_value("")
            page.get_by_role("button", name="Back to saved connections").click()
            expect(page.get_by_label("Password", exact=True)).to_have_count(0)
            print(f"PASS {width}px: delayed network, denied clipboard, cleared password, safe retry")
            return
        page.get_by_label("Password", exact=True).fill("invalid-candidate")
        page.get_by_role("button", name="Confirm password and copy").click()
        expect(page.get_by_text("Password confirmation failed.", exact=True)).to_be_visible()
        assert page.evaluate("navigator.clipboard.readText()") == "fixture clipboard starting value"
        expect(page.get_by_label("Password", exact=True)).to_have_value("")
        page.get_by_label("Password", exact=True).fill(PASSWORD)
        page.get_by_role("button", name="Confirm password and copy").click()
        expect(page.get_by_text("Key copied to your clipboard.", exact=True)).to_be_visible()
        assert page.evaluate("navigator.clipboard.readText()") == KEY
        assert KEY not in page.content()
        assert PASSWORD not in page.content()
        assert page.evaluate("value => !JSON.stringify([localStorage, sessionStorage]).includes(value)", KEY)
        assert vault_calls == ["GET", "POST", "POST"]
        assert page.evaluate("innerWidth === document.documentElement.scrollWidth")
        page.evaluate("navigator.clipboard.writeText('')")
        print(f"PASS {width}px: explicit copy, retry, clipboard only, without storing synthetic key")


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(StaticPageHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            with p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
                for width, enabled, denied in ((390, False, False), (390, True, False),
                                               (1440, True, False), (390, True, True)):
                    verify(browser, f"http://127.0.0.1:{server.server_port}", width, enabled, denied)
        server.shutdown()
