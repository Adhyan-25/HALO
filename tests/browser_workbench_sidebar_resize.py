"""Desktop split-pane resizing and unchanged mobile drawer."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from browser_workbench_chat import FIXTURE, QuietHandler


def verify(browser, base):
    page = browser.new_page(viewport={"width": 1440, "height": 860}, reduced_motion="reduce")
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
    page.add_init_script("(" + FIXTURE + ")();")
    page.goto(base + "/workbench.html")
    grip = page.get_by_role("separator", name="Resize chat sidebar")
    sidebar = page.locator("#chat-sidebar")

    def width():
        return round(sidebar.bounding_box()["width"])

    assert width() == 248
    assert grip.is_visible(), "Desktop Workbench needs a named sidebar resize grip"
    grip.focus()
    grip.press("ArrowRight")
    assert width() == 264 and grip.get_attribute("aria-valuenow") == "264"
    box = grip.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + 45
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 88, y, steps=4)
    page.mouse.up()
    assert width() == 352
    page.reload()
    assert width() == 352
    page.locator("#chat-sidebar-toggle").click()
    assert grip.is_hidden()
    page.locator("#chat-sidebar-toggle").click()
    assert width() == 352
    grip.press("End")
    assert width() == 420
    page.set_viewport_size({"width": 768, "height": 860})
    assert width() <= 323
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    grip.press("Home")
    assert width() == 180
    grip.press("Enter")
    assert width() == 248
    page.set_viewport_size({"width": 390, "height": 860})
    page.locator("#workbench-menu-open").click()
    assert sidebar.is_visible() and grip.is_hidden()
    assert page.locator("#sidebar-new-chat").is_visible()
    page.set_viewport_size({"width": 1440, "height": 860})
    grip.wait_for(state="visible")
    assert width() == 248
    page.close()
    print("PASS keyboard/mouse sizing, persistence, viewport clamp and unchanged mobile drawer")


if __name__ == "__main__":
    assets = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=assets)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            verify(browser, f"http://127.0.0.1:{server.server_port}")
            browser.close()
        server.shutdown()
