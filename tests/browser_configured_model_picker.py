"""Optional Chromium: connected models in the picker, no external requests."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def verify(browser, base, width):
    page = browser.new_page(viewport=dict(width=width, height=820), has_touch=width<500,
                            is_mobile=width<500, reduced_motion="reduce")
    calls = []
    page.set_default_timeout(2800)
    def route(req):
        url = req.request.url
        if not url.startswith(base + "/"):
            req.abort()
        elif url == base + "/api/state":
            req.fulfill(json={"settings":{"local_model":"llama3.2:3b"},"runs":[]})
        elif url == base + "/api/relay":
            calls.append(req.request.method)
            req.fulfill(json={"runtime":"local","desktop":True,"server_providers":{},"local_models":[]})
        elif "/api/" in url:
            req.fulfill(status=404,json={})
        else:
            req.continue_()
    page.route("**/*", route)
    page.goto(base + "/workbench.html")
    page.wait_for_function("window.haloReady")
    page.locator("#primary-trigger").click()
    page.locator("#browse-models").click()
    page.wait_for_function("location.hash === '#models'")
    assert not page.locator("#model-picker").evaluate("el=>el.open")
    page.evaluate("providerKeyStore.set('gemini','fixture-only'); navigate('workbench'); renderSlotControls()")
    page.locator("#primary-trigger").click()
    assert page.locator('#model-results [data-model-id^="gemini:"]').count()
    assert page.locator('#model-results button', has_text="Connect Anthropic").count()
    page.keyboard.press("Escape")
    page.evaluate("""() => {
      providerKeyStore.set("gemini", "fixture-only");
      providerKeyStore.set("openrouter", "fixture-only");
      providerKeyStore.set("anthropic", "another-fixture");
      routingPool["gemini:gemini-2.5-flash-lite"] = { enabled:true };
      routingPool["openrouter:openrouter/free"] = { enabled:true };
      runtimeInfo.local_models=["llama3.2:3b"];
      installLocalTaskModels(runtimeInfo.local_models);
      navigate("workbench");
      renderSlotControls();
    }""")
    page.get_by_role("button", name="Choose a model, current: Smart routing", exact=True).click()
    options = page.locator("#model-results .model-option")
    assert set(options.evaluate_all("rows=>rows.map(r=>r.dataset.modelId)")) >= {
        "gemini:gemini-2.5-flash-lite", "smart-routing", "ollama:llama3.2:3b"
    }
    assert page.evaluate("innerWidth === document.documentElement.scrollWidth")
    page.get_by_role("button", name="llama3.2:3b Local", exact=True).click()
    assert not page.locator("#model-picker").evaluate("el=>el.open")
    assert "llama3.2:3b" in page.locator("#primary-label").inner_text()
    choose = page.locator("#primary-trigger")
    page.locator("#goal").fill("Keep this conversation draft")
    choose.click()
    local = page.get_by_role("button", name="Favorite llama3.2:3b", exact=True)
    local.click()
    assert local.get_attribute("aria-pressed") == "true"
    assert local.evaluate("(button) => document.activeElement === button")
    gemini = page.get_by_role("button", name="Favorite Gemini 2.5 Flash-Lite", exact=True)
    gemini.click()
    next_model = page.get_by_role("button", name="Next favorite", exact=True)
    assert next_model.is_enabled()
    assert page.evaluate("""() => {
      const { left, right } = document.querySelector('#model-picker').getBoundingClientRect();
      return left >= 0 && right <= innerWidth;
    }""")
    page.screenshot(path=f"/tmp/halo-favorites-{width}.png")
    if width == 1280:
        page.keyboard.press("Escape")
        page.keyboard.press("Control+Alt+p")
    else:
        next_model.click()
    assert "Gemini 2.5 Flash-Lite" in page.locator("#primary-label").inner_text()
    assert page.locator("#goal").input_value() == "Keep this conversation draft"
    assert page.evaluate("location.hash === '' || location.hash === '#workbench'")
    page.keyboard.press("Control+Alt+p")
    assert "llama3.2:3b" in page.locator("#primary-label").inner_text()
    page.evaluate("strictZeroCostControl.checked = true")
    page.keyboard.press("Control+Alt+p")
    assert "llama3.2:3b" in page.locator("#primary-label").inner_text()
    page.evaluate("""() => {
      strictZeroCostControl.checked = false;
      routingPrefs.save({privacy:"local-only"});
    }""")
    page.keyboard.press("Control+Alt+p")
    assert "llama3.2:3b" in page.locator("#primary-label").inner_text()
    page.evaluate('routingPrefs.save({privacy:"hybrid"}); busy = true')
    choose.click()
    assert next_model.is_disabled()
    assert page.locator('#model-results .model-option[data-model-id="gemini:gemini-2.5-flash-lite"]').is_disabled()
    page.keyboard.press("Escape")
    page.keyboard.press("Control+Alt+p")
    assert "llama3.2:3b" in page.locator("#primary-label").inner_text()
    page.evaluate("busy = false; installLocalTaskModels([]); runtimeInfo.local_models = []; renderSlotControls()")
    page.keyboard.press("Control+Alt+p")
    assert "Gemini 2.5 Flash-Lite" in page.locator("#primary-label").inner_text()
    page.reload()
    page.wait_for_function("window.haloReady")
    page.evaluate("""
      providerKeyStore.set('gemini','fixture-only');
      routingPool['gemini:gemini-2.5-flash-lite'] = {enabled:true};
      renderSlotControls();
    """)
    choose.click()
    assert gemini.get_attribute("aria-pressed") == "true"
    gemini.click()
    assert gemini.get_attribute("aria-pressed") == "false"
    gemini.click()
    page.keyboard.press("Escape")
    page.evaluate("togglePrivateChat()")
    before = page.evaluate("JSON.stringify({...localStorage})")
    page.keyboard.press("Control+Alt+p")
    choose.click()
    assert not gemini.is_visible()
    assert not next_model.is_visible()
    assert page.evaluate("JSON.stringify({...localStorage})") == before
    assert "POST" not in calls
    print(f"PASS connected picker, favorites, cycling, eligibility and incognito at {width}px", flush=True)
    page.close()


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    ThreadingHTTPServer.request_queue_size = 32
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"])
            for width in (320, 390, 1280):
                verify(browser, base, width)
            browser.close()
        server.shutdown()
