"""Run against a local static Workbench via Playwright; only synthetic records."""
import json
import os
from datetime import datetime, timedelta, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def verify(browser, base, width):
    page = browser.new_page(viewport={"width": width, "height": 800},
                            is_mobile=width < 500, has_touch=width < 500, accept_downloads=True)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    today = datetime.now(timezone.utc)
    def fixture(id_, ago, metrics, mode="live"):
        return dict(id=id_, mode=mode, status="completed", policy="adaptive",
                    goal="PRIVATE PROMPT", created_at=(today - timedelta(days=ago)).isoformat(), metrics=metrics)

    runs = [
        fixture("current", 0, dict(cloud_tokens=51, cloud_calls=2, cloud_cost_usd=0)),
        fixture("old", 12, dict(cloud_tokens=None, cloud_tokens_known=42, cloud_calls=1)),
        fixture("archive", 1, dict(cloud_tokens=9999), "demo"),
        dict(fixture("unknown", 0, {}), created_at="unknown"),
    ]
    page.add_init_script(f"localStorage.setItem('relay.workbench.runs.v2', JSON.stringify({json.dumps(runs)}));")
    page.goto(base + "/workbench.html#history")
    status = page.locator("#usage-history-summary")
    status.wait_for()
    assert "51 cloud tokens" in status.inner_text(), status.inner_text()
    assert "undated runs were excluded" in status.inner_text()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert page.locator("#usage-history-days tbody tr").count() == 1
    picker = page.get_by_label("Date range")
    picker.select_option("30")
    assert "93 known cloud tokens (incomplete)" in status.inner_text(), status.inner_text()
    assert page.locator("#usage-history-days tbody tr").count() == 2
    assert picker.evaluate("el=>document.activeElement===el") or picker.is_enabled()
    with page.expect_download() as event:
        page.get_by_role("button", name="Download daily CSV").click()
    download = event.value
    assert download.suggested_filename == "HALO-cloud-usage-30d.csv"
    csv = Path(download.path()).read_text()
    assert "PRIVATE PROMPT" not in csv and "9999" not in csv and "undated" not in csv
    assert "day_utc,runs,known_cloud_tokens" in csv and ",1,42,1,1,0,,1" in csv
    picker.select_option("all")
    assert "undated runs cannot appear" in status.inner_text()
    page.close()
    print(f"PASS usage filter and private CSV at {width}px", flush=True)


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"])
            for width in (320, 390, 1280):
                verify(browser, base, width)
            browser.close()
        server.shutdown()
