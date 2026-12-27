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

    page.goto(base + "/workbench.html")
    if width < 760:
        page.locator("#workbench-menu-open").click()
    page.locator("#settings-open").click()
    settings = page.get_by_role("dialog", name="Settings")
    expect(settings).to_be_visible()
    close = settings.get_by_role("button", name="Close settings")
    assert close.evaluate("e => Math.min(e.offsetWidth, e.offsetHeight) >= 44")
    advanced = settings.get_by_text("Advanced settings", exact=True)
    advanced.focus()
    advanced.press("Enter")
    expect(settings.get_by_text("Routing", exact=True)).to_be_visible()
    settings.evaluate("e => e.scrollTop = e.scrollHeight")
    assert close.evaluate("""e => { const r = e.getBoundingClientRect();
      return document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) === e; }""")
    close.click()
    expect(settings).to_be_hidden()
    if width < 760 and not page.locator("#workbench-menu").evaluate("e => e.open"):
        page.locator("#workbench-menu-open").click()
    page.locator("#settings-open").click()
    page.locator("#providers-open").click()
    connections = page.get_by_role("dialog", name="Connections")
    expect(connections).to_be_visible()
    for tab in connections.get_by_role("tab").all():
        assert tab.evaluate("e => e.offsetHeight >= 44")
    active_tab = connections.locator('[role=tab][aria-selected=true]')
    active_tab.focus()
    page.keyboard.press("End")
    expect(active_tab).to_have_text("Local Ollama")
    expect(active_tab).to_be_focused()
    expect(connections.get_by_role("tabpanel", name="Local Ollama")).to_be_visible()
    page.keyboard.press("Escape")
    expect(connections).to_be_hidden()
    if settings.is_visible():
        page.keyboard.press("Escape")
    expect(settings).to_be_hidden()

    goto("workbench.html#models", "Add models")
    title = page.get_by_role("heading", name="Add models")
    assert title.evaluate("e => parseFloat(getComputedStyle(e).fontSize) <= 38")
    filters = page.get_by_text("More filters and catalogue tools", exact=True)
    filters.focus()
    filters.press("Enter")
    expect(page.get_by_label("Sort by")).to_be_visible()
    page.get_by_label("Search catalogue").fill("fixture-nonmatching-query")
    expect(page.locator("#library-status")).to_contain_text("0 models")

    goto("workbench.html#history", "Your history")
    expect(page.get_by_role("heading", name="No saved chats yet")).to_be_visible()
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
