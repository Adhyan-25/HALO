"""Exercise HALO Workbench tools with synthetic providers and no real API calls."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from browser_public_release import PreviewServer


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
        elif route.request.url == base + "/workbench.html":
            response = route.fetch()
            route.fulfill(response=response, headers={
                **response.headers, "Content-Security-Policy": "default-src 'self'; img-src 'self' blob:;",
            })
        elif route.request.url.startswith(base + "/"):
            route.continue_()
        else:
            route.abort()
    page.route("**/*", intercept)
    page.goto(base + "/workbench.html")
    page.wait_for_function("() => window.haloReady")
    goal = page.locator("#goal")
    tools = page.locator("#composer-tools")
    toggle = tools.locator("summary")
    panel = tools.locator(".composer-tools-panel")
    toggle.focus()
    toggle.press("Enter")
    expect(panel).to_be_visible()
    assert panel.evaluate("""e=>{
      const a=e.getBoundingClientRect(), t=e.previousElementSibling.getBoundingClientRect();
      return a.height>=44 && a.top>=0 && a.bottom<=visualViewport.height+1 &&
        a.left>=0 && a.right<=innerWidth && (e.clientHeight===e.scrollHeight || getComputedStyle(e).overflowY==="auto") &&
        (Math.abs(a.top-t.bottom)<=9 || Math.abs(a.bottom-t.top)<=9);
    }""")
    expect(panel.get_by_role("button")).to_have_count(8)
    for action in ("My skills", "Scheduled prompts", "Saved memories"):
        expect(panel.get_by_role("button", name=action, exact=True)).to_be_visible()
    expect(panel.get_by_role("button", name="Project editor", exact=True)).to_be_visible()
    expect(panel.get_by_role("button", name="Attach files", exact=True)).to_be_visible()
    expect(panel.get_by_role("button", name="Task templates", exact=True)).to_have_count(0)
    assert panel.get_by_role("combobox").count() == 0
    assert panel.get_by_role("button").evaluate_all("es=>es.every(e=>e.offsetHeight>=44 && e.querySelector('svg[aria-hidden=true]'))")
    if os.getenv("HALO_TOOLS_SCREENSHOTS"):
        page.screenshot(path=f"/tmp/halo-tools-{width}-{theme}.png")
    page.keyboard.press("Tab")
    expect(panel.get_by_role("button", name="Local models & tools", exact=True)).to_be_focused()
    page.keyboard.press("Tab")
    first = panel.get_by_role("button", name="Attach files", exact=True)
    expect(first).to_be_focused()
    page.keyboard.press("Tab")
    expect(panel.get_by_role("button", name="My skills")).to_be_focused()
    page.keyboard.press("Escape")
    expect(panel).not_to_be_visible()
    expect(toggle).to_be_focused()

    toggle.press("Enter")
    with page.expect_file_chooser() as chooser:
        first.press("Enter")
    assert chooser.value.element.get_attribute("accept").find("image/png") >= 0
    page.keyboard.press("Escape")
    goal.fill("Keep this draft")
    goal.evaluate("""el => {
      const bytes = Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC'), c=>c.charCodeAt(0));
      const data = new DataTransfer();
      data.setData('text/plain', 'Image copied');
      data.items.add(new File([bytes], 'pasted.png', {type:'image/png'}));
      const e = new ClipboardEvent('paste', {clipboardData:data, bubbles:true, cancelable:true});
      el.dispatchEvent(e);
      if (!e.defaultPrevented) throw new Error('image paste was not handled');
    }""")
    expect(page.get_by_role("button", name="Remove attached image")).to_be_visible()
    expect(page.locator("#attached-image-preview")).to_be_visible()
    expect(page.locator("#attached-image-thumbnail")).to_have_js_property("naturalWidth", 1)
    assert goal.input_value() == "Keep this draft"
    page.get_by_role("button", name="Send request").click()
    expect(page.locator("#attachment-status")).to_contain_text("No image or text was sent")
    expect(goal).to_have_value("Keep this draft")
    page.locator("#attach-document-file").set_input_files({
        "name": "too-big.png", "mimeType": "image/png", "buffer": b"x" * (2 * 1024 * 1024 + 1),
    })
    expect(page.locator("#attachment-status")).to_contain_text("up to 2 MB")
    expect(page.locator("#attached-image-name")).to_have_text("pasted.png")
    plain_default = goal.evaluate("""el => {
      const transfer = new DataTransfer();
      transfer.setData('text/plain', 'clipboard text');
      return el.dispatchEvent(new ClipboardEvent('paste', {clipboardData:transfer, bubbles:true, cancelable:true}));
    }""")
    assert plain_default
    page.get_by_role("button", name="Remove attached image").press("Enter")
    expect(page.locator("#attached-image-preview")).not_to_be_visible()
    expect(goal).to_be_focused()

    goal.fill("Keep this draft")
    toggle.press("Enter")
    panel.get_by_role("button", name="Check cost and context").click()
    expect(panel).not_to_be_visible()
    preflight = page.get_by_role("dialog", name="Before you run")
    expect(preflight).to_be_visible()
    page.keyboard.press("Escape")
    expect(preflight).not_to_be_visible()
    expect(toggle).to_be_focused()
    assert goal.input_value() == "Keep this draft"

    toggle.press("Enter")
    panel.get_by_role("button", name="Incognito", exact=True).click()
    expect(panel).not_to_be_visible()
    toggle.press("Enter")
    exit_button = panel.get_by_role("button", name="Exit incognito", exact=True)
    expect(panel.get_by_role("button", name="My skills")).to_have_count(0)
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
    print(f"PASS compact Tools, keyboard, attach files and no templates, estimate, and incognito at {width}px {theme}", flush=True)


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with PreviewServer(("127.0.0.1", 0), partial(Quiet, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"])
            for width in (320, 390, 1440):
                for theme in ("light", "dark"):
                    check(browser, base, width, theme)
            browser.close()
        server.shutdown()
