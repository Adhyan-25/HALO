"""Exercise first-use recovery with a fresh profile, no accounts and no provider traffic."""
import os
from functools import partial
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from browser_public_release import PreviewServer, StaticPageHandler


def check(browser, origin, width, desktop):
    page = browser.new_page(viewport=dict(width=width, height=760), is_mobile=width < 500,
                            has_touch=width < 500, reduced_motion="reduce")
    page.set_default_timeout(6500)
    errors, calls = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def intercept(route):
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(origin + "/"):
            return route.abort()
        if path == "/api/relay":
            if request.method == "GET":
                return route.fulfill(json=dict(runtime="local" if desktop else "hosted",
                                               desktop=desktop, local_models=[]))
            call = request.post_data_json
            calls.append((call["model"], call["stage"]))
            return route.fulfill(json=dict(model=call["model"], text="Fixture response", input_tokens=9, output_tokens=2))
        if path == "/api/ram-engine":
            return route.fulfill(json=dict(state="off", ssd=True, files=[]))
        if path == "/api/local-models/setup":
            assert request.method == "GET"
            return route.fulfill(json=dict(running=False, installed=False, models=[], pull=dict(state="idle")))
        if path.startswith("/api/"):
            return route.fulfill(json={})
        return route.continue_()

    page.route("**/*", intercept)
    page.goto(origin + "/workbench#history")
    page.wait_for_function("window.haloReady", timeout=20000)
    expect(page.locator("#clear-history")).to_be_hidden()
    expect(page.locator("#usage-history-export")).to_be_hidden()
    page.get_by_role("button", name="Go to chat").click()
    draft = page.locator("#goal")
    expect(draft).to_be_focused()
    expect(page.locator("#primary-trigger .trigger-dot")).to_be_hidden()
    expect(page.locator("#chat-setup-hint")).to_be_visible()
    draft.fill("Help me plan my week")
    draft.press("Enter")
    picker = page.locator("#model-picker")
    expect(picker).to_be_visible()
    expect(picker).to_contain_text("Nothing was sent")
    expect(picker.locator('[data-model-id="smart-routing"]')).to_have_count(0)
    page.keyboard.press("Escape")
    expect(draft).to_have_value("Help me plan my week")
    page.locator("#primary-trigger").click()
    search = page.locator("#model-search")
    search.fill("ChatGPT")
    expect(picker.locator("#model-results")).to_contain_text("Connect OpenAI")
    search.fill("nonexistent-model-fixture")
    picker.get_by_role("button", name="Clear search").click()
    expect(search).to_be_focused()
    expect(search).to_have_value("")
    if desktop:
        picker.get_by_role("button", name="Find a local model").click()
        expect(page.locator("#model-downloads")).to_be_visible()
        expect(page.locator("#library-download")).to_be_visible()
        page.locator(".model-library-back").click()
        expect(draft).to_have_value("Help me plan my week")
        page.locator("#primary-trigger").click()
    if width == 1280:
        page.locator("#browse-models").click()
        page.get_by_role("button", name="Connect provider: Gemini 2.5 Flash", exact=True).click()
    else:
        page.locator("#model-search").fill("Gemini 2.5 Flash")
        picker.get_by_role("button", name="Gemini 2.5 Flash Connect Google Gemini", exact=True).click()
    panel = page.locator("#provider-panel")
    panel.get_by_role("button", name="Connect", exact=True).click()
    expect(panel).to_contain_text("API key first")
    panel.get_by_label("Google Gemini API key", exact=True).fill("fixture-no-real-key")
    panel.get_by_role("button", name="Connect", exact=True).click()
    expect(page.locator("#providers")).to_be_hidden()
    expect(draft).to_be_focused()
    expect(draft).to_have_value("Help me plan my week")
    expect(page.locator("#primary-label")).to_have_text("Gemini 2.5 Flash")
    expect(page.locator(".chat-start")).to_be_hidden()
    expect(page.locator("#first-destination")).to_contain_text("Google Gemini online")
    assert not calls
    draft.press("Enter")
    page.wait_for_function("() => !busy && selectedRun?.status === 'completed'")
    assert calls == [("gemini-2.5-flash", "reply")], calls
    if width == 1280:
        page.locator('a[href="#models"]').first.click()
        page.get_by_role("button", name="Use in Workbench: Gemini 2.5 Flash-Lite", exact=True).click()
        expect(page.locator("#primary-label")).to_have_text("Gemini 2.5 Flash-Lite")
        expect(draft).to_be_focused()
        assert len(calls) == 1
    assert not errors, errors
    page.close()
    print(f"PASS first chat at {width}px, desktop={desktop}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1] / "web"
    with PreviewServer(("127.0.0.1", 0), partial(StaticPageHandler, directory=str(root))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as tools:
            browser = tools.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None)
            for width, desktop in [(390, False), (1280, False), (1100, True)]:
                check(browser, f"http://127.0.0.1:{server.server_port}", width, desktop)
            browser.close()
        server.shutdown()
