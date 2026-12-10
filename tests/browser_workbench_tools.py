"""Exercise HALO Workbench tools with synthetic providers and no real API calls."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def check(browser, base, width, theme):
    page = browser.new_page(viewport={"width": width, "height": 660}, is_mobile=width < 500,
                            has_touch=width < 500, reduced_motion="reduce")
    page.add_init_script(f"localStorage.setItem('halo-theme', '{theme}')")
    def intercept(route):
        if route.request.url.startswith(base + "/api/"):
            route.fulfill(json={})
        elif route.request.url.startswith(base + "/"):
            route.continue_()
        else:
            route.abort()
    page.route("**/*", intercept)
    page.goto(base + "/workbench.html")
    goal = page.locator("#goal")
    tools = page.locator("#composer-tools")
    toggle = tools.locator("summary")
    panel = tools.locator(".composer-tools-panel")
    toggle.focus()
    toggle.press("Enter")
    expect(panel).to_be_visible()
    assert panel.evaluate("""e=>{
      const a=e.getBoundingClientRect(), t=e.previousElementSibling.getBoundingClientRect();
      return a.height<=204 && a.top>=0 && a.bottom<=visualViewport.height+1 &&
        a.left>=0 && a.right<=innerWidth && a.height===e.scrollHeight+2 &&
        (Math.abs(a.top-t.bottom)<=9 || Math.abs(a.bottom-t.top)<=9);
    }""")
    assert panel.get_by_role("button").count() == 4
    assert panel.get_by_role("combobox").count() == 0
    assert panel.get_by_role("button").evaluate_all("es=>es.every(e=>e.offsetHeight>=44 && e.querySelector('svg[aria-hidden=true]'))")
    if os.getenv("HALO_TOOLS_SCREENSHOTS"):
        page.screenshot(path=f"/tmp/halo-tools-{width}-{theme}.png")
    page.keyboard.press("Tab")
    first = panel.get_by_role("button", name="Attach document", exact=False)
    expect(first).to_be_focused()
    page.keyboard.press("Escape")
    expect(panel).not_to_be_visible()
    expect(toggle).to_be_focused()

    goal.fill("Keep this draft")
    toggle.press("Enter")
    panel.get_by_role("button", name="Task templates", exact=True).press("Enter")
    expect(panel).not_to_be_visible()
    dialog = page.get_by_role("dialog", name="Task templates")
    expect(dialog).to_be_visible()
    picker = dialog.get_by_role("combobox")
    expect(picker).to_be_focused()
    assert goal.input_value() == "Keep this draft"
    page.keyboard.press("Escape")
    expect(dialog).not_to_be_visible()
    expect(toggle).to_be_focused()
    toggle.press("Enter")
    panel.get_by_role("button", name="Task templates", exact=True).click()
    picker.select_option("source-comparison")
    dialog.get_by_role("button", name="Insert into request").click()
    expect(dialog).not_to_be_visible()
    expect(goal).to_be_focused()
    assert goal.input_value().startswith("Keep this draft\n\nCompare")
    assert goal.evaluate("e=>e.value.substring(e.selectionStart,e.selectionEnd)").startswith("[replace")

    toggle.press("Enter")
    panel.get_by_role("button", name="Check cost and context").click()
    expect(panel).not_to_be_visible()
    preflight = page.get_by_role("dialog", name="Before you run")
    expect(preflight).to_be_visible()
    page.keyboard.press("Escape")
    expect(preflight).not_to_be_visible()
    expect(toggle).to_be_focused()

    toggle.press("Enter")
    panel.get_by_role("button", name="Incognito", exact=True).click()
    expect(panel).not_to_be_visible()
    toggle.press("Enter")
    exit_button = panel.get_by_role("button", name="Exit incognito", exact=True)
    expect(exit_button).to_have_attribute("aria-pressed", "true")
    assert exit_button.locator("svg").count() == 1
    page.locator("#goal").click()
    expect(panel).not_to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")

    # After the composer moves to the bottom in an active chat, Tools flips up
    # instead of expanding down beyond the viewport.
    page.evaluate("""() => {
      const workbench = document.querySelector('#workbench');
      workbench.classList.add('has-answer');
      const trace = workbench.querySelector('.trace-panel');
      trace.hidden = false;
      trace.style.minHeight = '110vh';
      window.scrollTo(0, document.documentElement.scrollHeight);
    }""")
    toggle.press("Enter")
    expect(panel).to_be_visible()
    assert panel.evaluate("""e=>{
      const a=e.getBoundingClientRect(), t=e.previousElementSibling.getBoundingClientRect();
      return a.top>=0 && a.bottom<=t.top && Math.abs(a.bottom-t.top)<=9;
    }""")
    page.locator("#primary-trigger").focus()
    expect(panel).not_to_be_visible()
    page.close()
    print(f"PASS compact Tools, keyboard, templates, estimate, and incognito at {width}px {theme}", flush=True)


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"])
            for width in (320, 390, 1440):
                for theme in ("light", "dark"):
                    check(browser, base, width, theme)
            browser.close()
        server.shutdown()
