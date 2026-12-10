"""Optional Chromium fixture: check a synthetic OpenRouter key from Workbench History."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"])
            for width in (390, 1280):
                page = browser.new_page(viewport={"width": width, "height": 820}, has_touch=width < 500, is_mobile=width < 500)
                checks = []
                def intercept(route):
                    if not route.request.url.startswith(base + "/"):
                        route.abort()
                    elif route.request.url == base + "/api/relay" and route.request.method == "POST":
                        checks.append(route.request.post_data_json)
                        route.fulfill(json={"state":"available","limit":10.55,"limit_remaining":0,
                                            "limit_reset":"weekly","free_model_daily_requests":{"limit":50,"remaining":None}})
                    else:
                        route.continue_()
                page.route("**/*", intercept)
                page.goto(base + "/workbench.html#history")
                page.get_by_text("OpenRouter key allowance", exact=True).click()
                button = page.get_by_role("button", name="Check reported limits")
                button.click()
                status = page.locator("#openrouter-allowance-status")
                assert "Connect an OpenRouter key" in status.inner_text()
                assert not checks
                page.evaluate("providerKeyStore.set('openrouter','synthetic-browser-only-key')")
                button.click()
                page.wait_for_function("document.querySelector('#openrouter-allowance-status').textContent.includes('USD 0.00')")
                assert "50 requests per UTC day, where applicable" in status.inner_text()
                assert "synthetic-browser-only-key" not in status.inner_text()
                assert "remaining of" not in status.inner_text()
                assert checks == [{"action":"check_openrouter_allowance","api_key":"synthetic-browser-only-key"}]
                assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
                print(f"PASS explicit metadata only, no prompt or inference at {width}px", flush=True)
                page.close()
            browser.close()
        server.shutdown()
