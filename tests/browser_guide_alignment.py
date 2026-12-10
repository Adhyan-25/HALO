"""Optional Chromium check for the setup guide's native disclosure rows."""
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
            for width, theme in ((320, "light"), (390, "dark"), (430, "light"), (1280, "dark")):
                page = browser.new_page(viewport=dict(width=width, height=820), has_touch=width<500,
                                        is_mobile=width<500, reduced_motion="reduce", color_scheme=theme)
                page.add_init_script(f"localStorage.setItem('halo-theme', {theme!r})")
                page.goto(base + "/guide.html")
                assert page.locator("html").get_attribute("data-theme") == theme
                rows = page.locator(".minimal-list > .minimal-disclosure > summary")
                assert rows.count() == 7
                geometry = rows.evaluate_all("""rows=>rows.map(r=>{
                  const a=r.getBoundingClientRect(), css=getComputedStyle(r), d=getComputedStyle(r.parentElement);
                  const mark=getComputedStyle(r,'::after');
                  return [a.x, a.width, a.height, parseFloat(css.paddingInlineStart),
                    parseFloat(css.paddingInlineEnd), parseFloat(d.borderInlineStartWidth), mark.width, css.display];
                })""")
                first = geometry[0]
                assert all(row == first for row in geometry), (width, geometry)
                assert first[2] >= 44 and first[3] >= 14 and first[3] == first[4] and first[5] == 1, (width, first)
                assert first[7] == "grid"
                assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
                rows.nth(1).focus()
                page.keyboard.press("Enter")
                assert rows.nth(1).evaluate("el=>el.parentElement.open")
                assert page.locator("#topic-cloud .minimal-detail").is_visible()
                assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
                page.keyboard.press("Enter")
                assert not rows.nth(1).evaluate("el=>el.parentElement.open")
                page.get_by_text("Run a model on your computer", exact=True).click()
                assert page.get_by_text("Scan this PC", exact=True).is_visible()
                assert not page.get_by_text("Quantization", exact=True).is_visible()
                page.get_by_text("Advanced: Model size and quality", exact=True).press("Enter")
                assert page.get_by_text("Quantization", exact=True).is_visible()
                assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
                print(f"PASS guide rows and keyboard disclosure at {width}px ({theme})", flush=True)
                page.close()
            browser.close()
        server.shutdown()
