"""Exercise the finished Workbench metrics panel with a synthetic model."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from browser_workbench_chat import FIXTURE, QuietHandler


def verify(browser, base, width, dark, failed):
    page = browser.new_page(viewport={"width": width, "height": 860}, reduced_motion="reduce")
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
    fixture = FIXTURE
    if failed:
        fixture = fixture.replace("JSON.stringify(reply)", "'unreadable fixture reply'")
    page.add_init_script("(" + fixture + ")();")
    if dark:
        page.add_init_script("localStorage.setItem('halo-theme','dark')")
    page.goto(base + "/workbench.html")
    page.wait_for_function("window.haloReady && runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
      installLocalTaskModels(['fixture:latest']);
      routingPool['ollama:fixture:latest']={enabled:true};
      selectedSlots.primary='ollama:fixture:latest';
      form.elements.policy.value='local';
      renderSlotControls();syncForm();
    }""")
    page.locator("#goal").fill("Fixture task")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status === " + ("'failed'" if failed else "'completed'"))
    work = page.locator(".run-explanation")
    details = work.locator(".run-diagnostics")
    if not failed:
        assert not work.evaluate("el => el.open")
        work.locator(":scope > summary").click()
    assert not details.evaluate("el => el.open")
    attempt = work.locator(".trace-step").first
    attempt.locator(":scope > summary").press("Enter")
    assert attempt.evaluate("el => el.open")
    stage_metrics = attempt.locator(".step-info dl")
    expected_labels = ["Latency", "Input tokens", "Output tokens", "Est. API cost", "Tier"]
    assert stage_metrics.locator("dt").all_text_contents() == expected_labels
    assert stage_metrics.locator("dd").all_text_contents()[-2:] == ["$0 API", "Local / 0 cloud"]
    out = os.getenv("HALO_TEST_SCREENSHOTS")
    if out:
        attempt.screenshot(path=os.path.join(out, f"step-{width}-{'dark' if dark else 'light'}.png"))
    assert stage_metrics.locator(":scope > div").evaluate_all("""pairs => pairs.every(row => {
      const term = row.querySelector('dt').getBoundingClientRect();
      const value = row.querySelector('dd').getBoundingClientRect();
      return value.left > term.left && Math.abs(term.top - value.top) < 5 &&
        value.right <= row.getBoundingClientRect().right && getComputedStyle(row).display === 'grid';
    })"""), "each stage metric should have an aligned label and value on the same row"
    attempt.locator(":scope > summary").press("Enter")
    assert not attempt.evaluate("el => el.open")
    summary = details.locator(":scope > summary")
    summary.focus()
    summary.press("Enter")
    assert details.evaluate("el => el.open")
    if out:
        details.screenshot(path=os.path.join(out, f"metrics-{width}-{'dark' if dark else 'light'}.png"))
    assert not details.locator(".run-crt-summary").count(), "Workbench should not render the old dark CRT metrics block"
    values = details.locator(".run-metric-values")
    assert values.get_by_text("fixture:latest", exact=True).is_visible()
    assert values.get_by_text("Total time", exact=True).is_visible()
    assert values.get_by_text("Cloud tokens", exact=True).is_visible()
    assert values.get_by_text("Estimated spend", exact=True).is_visible()
    assert values.get_by_text("Status", exact=True).is_visible()
    assert values.get_by_text("Advanced settings", exact=True).count() == 0
    advanced = details.locator(".run-advanced-settings")
    assert not advanced.evaluate("el => el.open")
    advanced.locator(":scope > summary").click()
    assert advanced.get_by_text("Cloud budget", exact=True).is_visible()
    assert advanced.get_by_text("Cloud tokens reserved", exact=True).is_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert bool(page.locator(".result-ticket .step-error").count()) == failed
    summary.press("Enter")
    assert not details.evaluate("el => el.open")
    page.close()
    print(f"PASS {width}px {dark=} {failed=}: compact metrics, keyboard, run context and overflow")


if __name__ == "__main__":
    assets = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=assets)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            for args in ((320, False, True), (390, True, False), (1440, False, True)):
                verify(browser, f"http://127.0.0.1:{server.server_port}", *args)
            browser.close()
        server.shutdown()
