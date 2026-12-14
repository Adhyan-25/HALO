"""Check that Admin navigation depends on a verified server capability."""
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


WEB = Path(__file__).resolve().parents[1] / "web"
PAGES = {"/": "index", "/workbench": "workbench", "/why-halo": "why-halo",
         "/guide": "guide", "/account": "account", "/admin": "admin"}


def verify(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 840},
                            has_touch=width < 500, is_mobile=width < 500,
                            reduced_motion="reduce")
    page.set_default_timeout(5000)
    current = "guest"
    checks = []
    account = {"state": "signed-in", "account": {"display_name": "Test owner", "email": "test@example.invalid"}}

    def serve(route):
        nonlocal current
        url = urlsplit(route.request.url)
        if url.hostname not in {"halo.test", "127.0.0.1"}:
            return route.abort()
        if url.path == "/api/admin" and url.query == "capability=nav":
            checks.append(url.hostname)
            codes = {"guest": 401, "member": 403, "offline": 503, "owner": 200}
            return route.fulfill(status=codes[current], json={"can_admin": current == "owner"})
        if url.path == "/api/account":
            if url.hostname == "127.0.0.1":
                return route.fulfill(json={"state": "external"})
            if route.request.method == "GET":
                return route.fulfill(json={"state": "available"})
            payload = json.loads(route.request.post_data or "{}")
            if payload.get("action") == "sign-in":
                current = "owner"
                return route.fulfill(json=account)
            if payload.get("action") == "logout":
                current = "guest"
                return route.fulfill(json={"message": "Signed out."})
            return route.fulfill(json=account if current == "owner" else {"state": "guest"})
        if url.path.startswith("/api/"):
            return route.fulfill(status=503, json={"error": "No service used by this test."})
        asset = WEB / (PAGES[url.path] + ".html" if url.path in PAGES else url.path.lstrip("/"))
        if not asset.is_file():
            return route.fulfill(status=404, body="")
        return route.fulfill(path=str(asset), content_type=mimetypes.guess_type(asset)[0])

    page.route("**/*", serve)
    link = page.locator("[data-admin-nav]")
    for path in PAGES:
        current = "owner"
        page.goto("https://halo.test" + path)
        if path == "/workbench" and width < 500:
            page.get_by_role("button", name="Open Workbench menu").click()
        expect(link).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")

        for verdict in ("guest", "member", "offline"):
            current = verdict
            previous = len(checks)
            page.reload()
            if path == "/workbench" and width < 500:
                page.get_by_role("button", name="Open Workbench menu").click()
            expect(link).to_be_hidden()
            assert len(checks) > previous
    current = "guest"
    page.goto("https://halo.test/account")
    expect(link).to_be_hidden()
    page.get_by_label("Email address").fill("test@example.invalid")
    page.get_by_label("Password", exact=True).fill("fixture-only")
    page.get_by_role("button", name="Sign in", exact=True).click()
    expect(link).to_be_visible()
    page.get_by_role("button", name="Sign out", exact=True).click()
    expect(link).to_be_hidden()

    previous = len(checks)
    current = "owner"
    page.goto("http://127.0.0.1/account")
    expect(page.get_by_role("button", name="Open sign-in in browser")).to_be_visible()
    expect(link).to_be_hidden()
    assert "127.0.0.1" not in checks[previous:], "Desktop requested a hosted admin capability"
    page.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"]) as browser:
            for width in (390, 1440):
                verify(browser, width)
                print(f"PASS admin navigation at {width}px", flush=True)
