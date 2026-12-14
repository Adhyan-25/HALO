"""Real browser geometry and keyboard coverage for sidebar chat actions."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from browser_workbench_chat import FIXTURE, QuietHandler


def verify(browser, base, width, capture, baseline, fallback=False):
    mobile = width <= 760
    page = browser.new_page(viewport={"width": width, "height": 650}, has_touch=mobile,
                            is_mobile=mobile, reduced_motion="reduce")
    page.set_default_timeout(2000)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();")
    if fallback:
        page.add_init_script("Object.defineProperty(HTMLElement.prototype, 'showPopover', { value: undefined });")
    page.goto(base + "/workbench.html")
    page.wait_for_function("() => window.haloReady && historyBackendReady")
    page.evaluate("""() => mergeRuns(Array.from({ length: 18 }, (_, index) => ({
        id: 'menu-run-' + index, conversation_id: 'menu-chat-' + index,
        goal: index === 17 ? 'Test the long title that should truncate before the row controls'
          : index === 0 ? 'Archived training notes' : ['Model shortlist', 'Summary of review', 'Troubleshoot slow checkout'][index % 3] + ' ' + index,
        result: 'Synthetic example', status: 'completed', policy: 'local',
        created_at: new Date(Date.UTC(2026, 11, index + 1)).toISOString()
    })))""")
    if mobile:
        page.get_by_role("button", name="Open Workbench menu").click()
    menu_title = "Test the long title that should truncate before the row controls"
    trigger = page.get_by_label("Chat actions: " + menu_title, exact=True)
    trigger.scroll_into_view_if_needed()
    trigger.click()
    rename = page.get_by_role("button", name="Rename chat: " + menu_title, exact=True)
    expect(rename).to_be_visible()
    if capture and not fallback:
        page.screenshot(path=str(capture / f"{width}-menu.png"))
    before = page.locator("#chat-list .saved-chat-row").first.bounding_box()
    if baseline:
        page.close()
        return

    assert trigger.bounding_box()["width"] >= 44 and trigger.bounding_box()["height"] >= 44
    assert page.locator("#sidebar-new-chat").bounding_box()["height"] >= 44
    text = page.locator("#chat-list .saved-chat-row > span").first
    assert text.evaluate("el => el.scrollWidth > el.clientWidth && getComputedStyle(el).textOverflow === 'ellipsis'")
    pin = page.get_by_role("button", name="Pin chat: " + menu_title, exact=True)
    trash = page.get_by_role("button", name="Delete chat: " + menu_title, exact=True)
    assert pin.bounding_box()["y"] < rename.bounding_box()["y"] < trash.bounding_box()["y"]
    assert pin.bounding_box()["x"] == rename.bounding_box()["x"] == trash.bounding_box()["x"]
    assert all(button.bounding_box()["height"] >= 44 for button in (pin, rename, trash))
    assert all(button.locator("svg[aria-hidden=true]").count() == 1 for button in (pin, rename, trash))
    assert trash.get_attribute("class").find("destructive") >= 0
    assert trash.evaluate("""b => {
        const r = b.getBoundingClientRect();
        const hit = document.elementFromPoint(r.left + r.width/2, r.top + r.height/2);
        return b === hit || b.contains(hit);
    }""")
    page.keyboard.press("Escape")
    expect(rename).to_be_hidden()
    expect(trigger).to_be_focused()
    if not fallback:
        assert page.locator("#chat-list .saved-chat-row").first.bounding_box() == before
    if mobile:
        assert page.locator("#workbench-menu").evaluate("d => d.open")
    trigger.press("Enter")
    page.keyboard.press("Tab")
    expect(pin).to_be_focused()
    page.keyboard.press("Tab")
    expect(rename).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.get_by_role("dialog", name="Rename chat")).to_be_visible()
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    if mobile:
        assert page.locator("#workbench-menu").evaluate("d => d.open")

    last = page.get_by_label("Chat actions: Archived training notes", exact=True)
    last.scroll_into_view_if_needed()
    last.click()
    last_delete = page.get_by_role("button", name="Delete chat: Archived training notes", exact=True)
    expect(last_delete).to_be_visible()
    if capture and not fallback:
        page.screenshot(path=str(capture / f"{width}-bottom.png"))
    assert last_delete.evaluate("""b => {
        const r = b.getBoundingClientRect(), hit = document.elementFromPoint(r.left+r.width/2, r.top+r.height/2);
        return b === hit || b.contains(hit);
    }""")
    last_delete.click()
    dialog = page.get_by_role("dialog", name="Delete this chat?")
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="Cancel").click()
    expect(last).to_be_focused()
    assert page.evaluate("innerWidth === document.documentElement.scrollWidth")
    page.close()
    mode = "inline fallback" if fallback else "anchored overlay"
    print(f"PASS {width}px ({mode}): compact menu, real bottom hit targets, Escape/focus and title truncation")


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    directory = os.getenv("HALO_CHAT_MENU_SCREENSHOTS")
    capture = Path(directory) if directory else None
    if capture:
        capture.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as pw, pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
            baseline = bool(os.getenv("HALO_CHAT_MENU_CAPTURE_BASELINE"))
            for width in (320, 390, 1280):
                verify(browser, f"http://127.0.0.1:{server.server_port}", width, capture, baseline)
            if not baseline:
                verify(browser, f"http://127.0.0.1:{server.server_port}", 390, capture, False, fallback=True)
        server.shutdown()
