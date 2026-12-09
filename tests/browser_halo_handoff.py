"""Optional Chromium test for a single hero-to-nav decorative halo."""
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
            for width, motion in ((320, "reduce"), (390, "no-preference"), (768, "no-preference"), (1280, "no-preference")):
                page = browser.new_page(viewport=dict(width=width, height=800), has_touch=width<500,
                                        is_mobile=width<500, reduced_motion=motion)
                page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
                page.goto(base + "/")
                ring = page.locator(".home-halo-travel")
                brand = page.get_by_role("link", name="HALO home")
                header = page.locator(".halo-header")
                assert ring.count() == 1 and page.locator(".gold-orbit").count() == 1
                assert brand.evaluate("e=>getComputedStyle(e,'::before').backgroundImage") == "none"
                assert not page.locator(".nav-brand-orbit").count()
                assert page.evaluate("innerWidth===document.documentElement.scrollWidth")
                start = ring.bounding_box()
                assert start["y"] > header.bounding_box()["height"]
                if motion != "reduce":
                    initial = ring.locator("canvas").evaluate("e=>e.toDataURL()")
                    page.wait_for_timeout(180)
                    assert ring.locator("canvas").evaluate("e=>e.toDataURL()") != initial
                    page.evaluate("(y)=>window.scrollTo({top:y,behavior:'instant'})", round((start["y"] - 15) * .43))
                    page.wait_for_timeout(120)
                    mid = ring.bounding_box()
                    assert mid["width"] < start["width"] and mid["y"] < start["y"]
                page.evaluate("window.scrollTo({top:1000,behavior:'instant'})")
                page.wait_for_function("document.querySelector('.home-halo-travel').dataset.docked==='true'")
                dock = ring.bounding_box()
                word = brand.bounding_box()
                assert abs(dock["x"] + dock["width"]/2 - (word["x"] + word["width"]/2)) < 2
                assert word["y"] <= dock["y"] <= word["y"] + 3 and dock["height"] <= 14.1
                assert int(ring.evaluate("e=>getComputedStyle(e).zIndex")) > int(header.evaluate("e=>getComputedStyle(e).zIndex"))
                assert ring.evaluate("e=>getComputedStyle(e).pointerEvents") == "none"
                page.wait_for_function("getComputedStyle(document.querySelector('.home-halo-travel canvas')).visibility === 'visible'")
                sample = ring.locator("canvas").evaluate("e=>e.toDataURL()")
                page.wait_for_timeout(180)
                assert (ring.locator("canvas").evaluate("e=>e.toDataURL()") != sample) == (motion != "reduce")
                if width == 390:
                    page.screenshot(path="/tmp/HALO-docked.png")
                page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                page.wait_for_function("document.querySelector('.home-halo-travel').dataset.docked==='false'")
                assert abs(ring.bounding_box()["x"] - start["x"]) < 2
                print(f"PASS one halo travels and returns at {width}px ({motion})", flush=True)
                page.close()
            page = browser.new_page(viewport=dict(width=390, height=800), has_touch=True, is_mobile=True)
            for path in ("workbench", "guide", "why-halo", "account", "admin", "effort", "plan-comparison"):
                page.goto(f"{base}/{path}.html")
                brand = page.get_by_role("link", name="HALO home")
                assert brand.count() == 1
                canvas = brand.locator(".nav-brand-orbit canvas")
                canvas.wait_for()
                assert brand.evaluate("e=>getComputedStyle(e,'::before').content") == "none", path
                assert page.locator(".home-halo-travel").count() == 0
                sample = canvas.evaluate("e=>e.toDataURL()")
                page.wait_for_timeout(160)
                assert canvas.evaluate("e=>e.toDataURL()") != sample, path
                assert canvas.evaluate("""e=>{
                    const pixels=e.getContext('2d').getImageData(0,0,e.width,e.height).data;
                    let darkInk=0;
                    for (let i=0;i<pixels.length;i+=4) if(pixels[i+3]>150 && pixels[i]<183 && pixels[i+1]<125) darkInk++;
                    return darkInk>10;
                }"""), path
            print("PASS same animated, light-mode contrast mark on seven other pages", flush=True)
            browser.close()
        server.shutdown()
