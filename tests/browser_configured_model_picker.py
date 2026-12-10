"""Optional Chromium: only configured models in the picker, no external requests."""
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
    add = page.get_by_role("button", name="Add models", exact=True)
    add.click()
    page.wait_for_function("location.hash === '#models'")
    assert not page.locator("#model-picker").evaluate("el=>el.open")
    page.evaluate("providerKeyStore.set('gemini','fixture-only'); navigate('workbench'); renderSlotControls()")
    assert page.get_by_role("button", name="Add models", exact=True).is_visible()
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
    page.get_by_role("button", name="Choose a model", exact=True).click()
    options = page.locator("#model-results .model-option")
    assert options.count() == 3
    assert set(options.evaluate_all("rows=>rows.map(r=>r.dataset.modelId)")) == {
        "gemini:gemini-2.5-flash-lite", "openrouter:openrouter/free", "ollama:llama3.2:3b"
    }
    assert page.evaluate("innerWidth === document.documentElement.scrollWidth")
    page.get_by_role("button", name="llama3.2:3b", exact=False).click()
    assert not page.locator("#model-picker").evaluate("el=>el.open")
    assert "llama3.2:3b" in page.locator("#primary-label").inner_text()
    assert "POST" not in calls
    print(f"PASS empty route and three configured choices at {width}px", flush=True)
    page.close()


def verify_saved_openrouter(browser, base, width):
    page = browser.new_page(viewport=dict(width=width, height=820), has_touch=width < 500,
                            is_mobile=width < 500, reduced_motion="reduce")
    page.set_default_timeout(3500)
    writes = []

    def route(req):
        path = req.request.url.removeprefix(base)
        method = req.request.method
        if not req.request.url.startswith(base + "/"):
            return req.abort()
        if path.startswith("/api/") and method != "GET" and path != "/api/account":
            writes.append((method, path))
            return req.fulfill(status=403, json={})
        if path == "/api/relay":
            return req.fulfill(json={"runtime": "vercel", "server_providers": {}})
        if path == "/api/account":
            return req.fulfill(json={"state": "signed-in"})
        if path == "/api/vault":
            return req.fulfill(json={"connections": [{"provider": "openrouter", "masked": "••••test"}]})
        if path.startswith("/api/"):
            return req.fulfill(status=404, json={})
        return req.continue_()

    page.route("**/*", route)
    try:
        page.goto(base + "/workbench.html#models")
        page.wait_for_function("Boolean(savedConnections.openrouter)")
        page.get_by_role("button", name="Connect a provider", exact=True).click()
        page.get_by_role("tab", name="OpenRouter", exact=True).click()
        assert page.get_by_label("OpenRouter API key").input_value() == ""
        page.get_by_role("button", name="Connect", exact=True).click()
        assert page.get_by_text("Paste a valid OpenRouter API key.", exact=True).is_visible()
        page.get_by_role("checkbox", name="Use saved key", exact=True).check()
        page.get_by_role("button", name="Connect", exact=True).click()
        tab = page.get_by_role("tab", name="✓ OpenRouter", exact=True)
        tab.wait_for(timeout=2000)
        assert page.get_by_text("Account key", exact=True).is_visible()
        assert page.get_by_role("button", name="Use model", exact=True).evaluate(
            "button => button === document.activeElement"
        )
        assert not writes, writes
        print(f"PASS saved OpenRouter activation without provider requests at {width}px", flush=True)
    finally:
        page.close()


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"])
            for width in (320, 390, 1280):
                verify_saved_openrouter(browser, base, width)
                verify(browser, base, width)
            browser.close()
        server.shutdown()
