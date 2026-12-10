"""Chromium layout and copy review using synthetic Ollama replies, never live API calls."""
import os
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from browser_workbench_chat import FIXTURE, QuietHandler


def verify(browser, base, width, theme, capture, check=True):
    page = browser.new_page(viewport={"width": width, "height": 880},
                            has_touch=width < 600, is_mobile=width < 600, reduced_motion="reduce")
    page.route("**/*", lambda route: route.continue_()
               if route.request.url.startswith(base + "/") else route.abort())
    page.add_init_script(f"""localStorage.setItem('halo-theme', '{theme}');
      Object.defineProperty(navigator, 'clipboard', {{value: {{
        writeText: async text => {{
          if (window.clipboardDenied) throw new Error('Fixture clipboard denied');
          window.copiedText = text;
        }}
      }}}});""")
    fixture = FIXTURE.replace(
        "'First answer'",
        r"'First answer\n\nHere is the route I used to resolve the example:\n\n"
        r"- Read the task and check the available models.\n- Draft the response with the selected model.\n\n"
        "This is only a sample run.'",
    )
    page.add_init_script("(" + fixture + ")();")
    page.goto(base + "/workbench.html")
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
      installLocalTaskModels(['fixture:latest']);
      routingPool['ollama:fixture:latest'] = {enabled:true};
      selectedSlots.primary = 'ollama:fixture:latest';
      form.elements.policy.value = 'local';
      renderSlotControls(); syncForm();
    }""")
    tag = f"{width}-{theme}"
    if capture:
        page.screenshot(path=str(capture / f"{tag}-empty.png"), animations="disabled")
    page.locator("#goal").fill("Hi")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status === 'completed'")
    if capture:
        page.screenshot(path=str(capture / f"{tag}-answer.png"), animations="disabled")
    if not check:
        page.close()
        return
    result = page.locator("#trace .result-ticket")
    copy = result.get_by_role("button", name="Copy response")
    assert copy.count() == 1 and copy.locator("svg").is_visible()
    assert result.evaluate("""el => {
      const body = el.querySelector('.assistant-content').getBoundingClientRect();
      const action = el.querySelector('.assistant-actions').getBoundingClientRect();
      return Math.abs(body.left-action.left) < 1 && action.top >= body.bottom;
    }""")
    assert page.evaluate("""() => {
      const w = document.querySelector('#workbench').getBoundingClientRect();
      const p = document.querySelector('.prompt-composer').getBoundingClientRect();
      const t = document.querySelector('#trace').getBoundingClientRect();
      const row = [...document.querySelectorAll('.composer-rail :is(summary,button)')]
        .filter(x => x.offsetParent && !x.closest('.composer-tools-panel'))
        .map(x => x.getBoundingClientRect());
      return w.width <= 768 && Math.abs(t.left-p.left)<1 && Math.abs(t.right-p.right)<1 &&
        row.every(x => x.height >= 44 && x.left >= p.left && x.right <= p.right) &&
        row.every(x => Math.abs(x.top-row[0].top)<2) &&
        t.left >= 12 && t.right <= innerWidth-12 && document.documentElement.scrollWidth === innerWidth;
    }""")
    copy.focus()
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Tab")
    assert copy.evaluate("el => el === document.activeElement && getComputedStyle(el).outlineStyle !== 'none'")
    copy.press("Enter")
    result.get_by_role("status").get_by_text("Copied", exact=True).wait_for()
    assert copy.evaluate("el => el === document.activeElement")
    assert page.evaluate("copiedText === selectedRun.result")
    page.evaluate("window.clipboardDenied = true")
    copy.press("Enter")
    result.get_by_role("status").get_by_text("Couldn’t copy", exact=True).wait_for()
    assert copy.evaluate("el => el === document.activeElement")
    page.locator("#goal").fill("Who are you?")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.goal === 'Who are you?'")
    previous = page.locator("#previous-turns article").first
    assert previous.get_by_text("First answer", exact=True).is_visible()
    page.evaluate("window.clipboardDenied = false")
    previous.get_by_role("button", name="Copy response").click()
    previous.get_by_role("status").get_by_text("Copied", exact=True).wait_for()
    assert page.evaluate("copiedText.includes('First answer')")
    assert page.locator("#trace").get_by_text("Follow-up answer", exact=True).is_visible()
    assert page.locator("html").get_attribute("data-theme") == theme
    page.close()
    print(f"PASS Workbench {tag}: alignment, touch controls, keyboard Copy, failure, earlier replies")


if __name__ == "__main__":
    assets = Path(__file__).resolve().parents[1] / "web"
    capture = Path(os.environ["HALO_CAPTURE"]) if os.getenv("HALO_CAPTURE") else None
    if capture:
        capture.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=assets)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            for width, theme in ((320, "light"), (390, "dark"), (1440, "light")):
                verify(browser, f"http://127.0.0.1:{server.server_port}", width, theme, capture,
                       check=not os.getenv("HALO_CAPTURE_ONLY"))
            browser.close()
        server.shutdown()
