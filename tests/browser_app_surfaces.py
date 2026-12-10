"""Offline Chromium check for HALO's functional screens. No real accounts or providers."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def verify(page, base, width, theme):
    def intercept(route):
        url = route.request.url
        if url == base + "/api/account":
            route.fulfill(json={"state": "available" if route.request.method == "GET" else "signed-out"})
        elif url.startswith(base + "/api/"):
            route.fulfill(json={})
        elif url.startswith(base + "/"):
            route.continue_()
        else:
            route.abort()
    page.route("**/*", intercept)
    page.add_init_script(f"localStorage.setItem('halo-theme', '{theme}')")

    def goto(path, title):
        page.goto(base + "/" + path)
        expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        assert page.locator("html").get_attribute("data-theme") == theme

    goto("workbench.html#models", "Add models")
    title = page.get_by_role("heading", name="Add models")
    assert title.evaluate("e => parseFloat(getComputedStyle(e).fontSize) <= 38")
    filters = page.get_by_text("Filters and catalogue tools", exact=True)
    filters.focus()
    filters.press("Enter")
    expect(page.get_by_label("Sort by")).to_be_visible()
    page.get_by_label("Search catalogue").fill("fixture-nonmatching-query")
    expect(page.locator("#library-status")).to_contain_text("0 models")

    goto("workbench.html#history", "Your history")
    expect(page.get_by_role("heading", name="No runs yet")).to_be_visible()
    allowance = page.get_by_text("OpenRouter key allowance", exact=True)
    allowance.focus()
    allowance.press("Enter")
    expect(page.get_by_role("button", name="Check reported limits")).to_be_visible()
    assert allowance.evaluate("e => e.getBoundingClientRect().height >= 44")

    goto("guide.html", "Setup guide")
    install = page.locator("#topic-first-run summary").first
    install.focus()
    install.press("Enter")
    expect(page.get_by_text("Click through", exact=True)).to_be_visible()
    page.get_by_text("Advanced: Command line", exact=True).click()
    assert page.locator("#path-cli").is_checked()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")

    goto("account.html", "Your HALO account")
    expect(page.get_by_label("Email address", exact=True)).to_be_visible()
    expect(page.get_by_label("Password", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Sign in", exact=True)).to_be_visible()
    if width <= 390:
        assert page.get_by_label("Email address", exact=True).evaluate("e => parseFloat(getComputedStyle(e).fontSize) >= 16")

    print(f"PASS routes, keyboard setup and History disclosures, and signed-out Account at {width}px {theme}")


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"), args=["--no-sandbox"])
            for width in (320, 390, 1280):
                for theme in ("light", "dark"):
                    page = browser.new_page(viewport={"width": width, "height": 840}, color_scheme=theme,
                                            reduced_motion="reduce", is_mobile=width < 500, has_touch=width < 500)
                    verify(page, base, width, theme)
                    page.close()
            browser.close()
        server.shutdown()
