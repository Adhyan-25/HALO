"""Check the HALO TV word-by-word entrance in web and desktop modes."""
import os
import sys
import tempfile
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from browser_public_release import StaticPageHandler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app


def verify(browser, server, width, reduced=False):
    origin = f"http://127.0.0.1:{server.server_port}"
    with browser.new_context(viewport={"width": width, "height": 900 if width > 500 else 844},
                             is_mobile=width < 500, has_touch=width < 500,
                             reduced_motion="reduce" if reduced else "no-preference") as context:
        page = context.new_page()
        page.set_default_timeout(5000)
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
        page.goto(origin + "/")
        # Avoid the unrelated splash obscuring the test window while it checks the TV.
        page.wait_for_function("!document.querySelector('#halo-loading:not([hidden])')")
        # Preserve the word entrance when the optional simulator is opened away from the viewport.
        page.locator("#routing-demo").evaluate("details => details.open = true")
        screen = page.locator("#console .screen")
        task = screen.locator(".screen-task")
        expect(task).to_have_text(">_ Plan how to troubleshoot a slow checkout.")
        if not reduced:
            words = task.locator(".demo-token")
            expect(words.first).to_have_css("opacity", "0")
            screen.evaluate("""screen => {
                window.demoFrames = [];
                const words = [...screen.querySelectorAll('.screen-task .demo-token')];
                function sample() {
                    const count = words.filter(word => +getComputedStyle(word).opacity > .5).length;
                    window.demoFrames.push(count);
                    if (count < words.length) requestAnimationFrame(sample);
                }
                requestAnimationFrame(sample);
                screen.scrollIntoView({block: 'center', behavior: 'instant'});
            }""")
            expect(words.last).to_have_css("opacity", "1")
            frames = page.evaluate("demoFrames")
            assert any(0 < count < words.count() for count in frames), frames
            expect(screen.locator(".screen-output .demo-token").last).to_have_css("opacity", "1")
        else:
            assert task.locator(".demo-token").count() == 0
            expect(task).to_be_visible()
        page.locator("#dispatch").click()
        expect(screen.locator(".screen-output")).to_have_text("Task completed. Model assessment passed.")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        print(f"PASS {width}px, reduced={reduced}, {type(server).__name__}", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, patch.object(app, "DATA", Path(tmp)), patch.object(app, "discover_local_model"), sync_playwright() as p:
        web = partial(StaticPageHandler, directory=ROOT / "web")
        with ThreadingHTTPServer(("127.0.0.1", 0), web) as public, app.create_server(0) as desktop:
            desktop.desktop = True
            for server in (public, desktop):
                Thread(target=server.serve_forever, daemon=True).start()
            try:
                with p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"]) as browser:
                    for server in (public, desktop):
                        for width in (390, 1440):
                            verify(browser, server, width)
                        verify(browser, server, 1440, reduced=True)
            finally:
                for server in (public, desktop):
                    server.shutdown()
