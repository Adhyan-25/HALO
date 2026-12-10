"""Optional Chromium test for a single hero-to-nav-to-download decorative halo."""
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
            for width, motion in ((320, "reduce"), (320, "no-preference"), (390, "no-preference"), (1280, "no-preference")):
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
                canvas = ring.locator("canvas")
                assert canvas.count() == 1, "The hero ring should use the original particle renderer"
                if motion == "reduce":
                    assert not canvas.is_visible()
                    assert "halo-logo.svg" in ring.evaluate("e=>getComputedStyle(e).backgroundImage")
                else:
                    canvas.wait_for(state="visible")
                    page.wait_for_function("""() => {
                        const canvas = document.querySelector('#home-travelling-halo canvas');
                        return canvas?.width > 100;
                    }""")
                    first_frame = canvas.evaluate("el => el.toDataURL()")
                    page.wait_for_function("(before) => document.querySelector('#home-travelling-halo canvas').toDataURL() !== before", arg=first_frame)
                if motion != "reduce":
                    page.evaluate("(y)=>window.scrollTo({top:y,behavior:'instant'})", round((start["y"] - 15) * .43))
                    page.wait_for_timeout(120)
                    mid = ring.bounding_box()
                    assert mid["width"] < start["width"] and mid["y"] < start["y"]
                page.evaluate("window.scrollTo({top:1000,behavior:'instant'})")
                page.wait_for_function("document.querySelector('.home-halo-travel').dataset.docked==='true'")
                dock = ring.bounding_box()
                word = brand.bounding_box()
                assert abs(dock["x"] + dock["width"]/2 - (word["x"] + word["width"]/2)) < 2
                assert word["y"] <= dock["y"] <= word["y"] + 3
                crown_height = brand.evaluate("e => parseFloat(getComputedStyle(e, '::before').height)")
                assert crown_height == 18, crown_height
                assert abs(dock["height"] - crown_height) < 0.15
                assert int(ring.evaluate("e=>getComputedStyle(e).zIndex")) > int(header.evaluate("e=>getComputedStyle(e).zIndex"))
                assert ring.evaluate("e=>getComputedStyle(e).pointerEvents") == "none"
                assert "halo-wordmark.svg" in ring.evaluate("e=>getComputedStyle(e).backgroundImage")
                assert ring.evaluate("e=>getComputedStyle(e).animationName") == "none"
                assert not canvas.is_visible()
                dock_frame = canvas.evaluate("el => el.toDataURL()")
                page.wait_for_timeout(140)
                assert canvas.evaluate("el => el.toDataURL()") == dock_frame
                poster = page.locator(".desktop-halo-anchor")
                assert poster.count() == 1 and not poster.inner_text()
                assert not page.locator(".desktop-glyph, .desktop-halo-anchor > *").count()
                scroll_poster = """(fraction) => {
                    const rect = document.querySelector('.desktop-halo-anchor').getBoundingClientRect();
                    window.scrollTo({top:scrollY+rect.top+rect.height/2-innerHeight*fraction,behavior:'instant'});
                }"""
                page.evaluate(scroll_poster, .80)
                if motion == "reduce":
                    page.wait_for_function("document.querySelector('.home-halo-travel').dataset.position === 'navbar'")
                else:
                    page.wait_for_function("document.querySelector('.home-halo-travel').dataset.position === 'download'")
                    assert dock["width"] < ring.bounding_box()["width"] < poster.bounding_box()["width"]
                page.evaluate(scroll_poster, .59)
                page.wait_for_function("document.querySelector('.home-halo-travel').dataset.position === 'download'")
                page.wait_for_timeout(320)
                overlay, target = ring.bounding_box(), poster.bounding_box()
                center = lambda box, axis, size: box[axis] + box[size] / 2
                assert abs(center(overlay, "x", "width") - center(target, "x", "width")) < 3
                assert abs(center(overlay, "y", "height") - center(target, "y", "height")) < 3
                assert overlay["width"] > dock["width"] and ring.count() == 1
                if motion != "reduce":
                    assert canvas.is_visible()
                if width == 390:
                    page.screenshot(path="/tmp/HALO-download-docked.png")
                page.evaluate(scroll_poster, -.15)
                page.wait_for_function("document.querySelector('.home-halo-travel').dataset.position === 'navbar'")
                page.evaluate(scroll_poster, .59)
                page.wait_for_function("document.querySelector('.home-halo-travel').dataset.position === 'download'")
                page.evaluate(scroll_poster, 1.15)
                page.wait_for_function("document.querySelector('.home-halo-travel').dataset.position === 'navbar'")
                page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                page.wait_for_function("document.querySelector('.home-halo-travel').dataset.docked==='false'")
                assert abs(ring.bounding_box()["width"] - start["width"]) < 1, "Returning to top should not ease over extra frames"
                assert abs(ring.bounding_box()["x"] - start["x"]) < 2
                print(f"PASS one halo travels to download and returns at {width}px ({motion})", flush=True)
                page.close()
            for width, theme in ((390, "light"), (390, "dark"), (1280, "light"), (1280, "dark")):
                page = browser.new_page(viewport=dict(width=width, height=800), has_touch=width<500, is_mobile=width<500)
                page.add_init_script(f"localStorage.setItem('halo-theme', '{theme}')")
                page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
                for path in ("workbench", "guide", "why-halo", "account", "admin", "effort", "plan-comparison"):
                    page.goto(f"{base}/{path}.html")
                    brand = page.get_by_role("link", name="HALO home")
                    if path == "workbench":
                        assert brand.count() == 0
                    else:
                        assert brand.count() == 1
                        assert "halo-wordmark.svg" in brand.evaluate("e=>getComputedStyle(e,'::before').backgroundImage"), path
                        assert brand.evaluate("e=>getComputedStyle(e,'::before').animationName") == "none", path
                    assert not page.locator(".nav-brand-orbit canvas, .home-halo-travel").count()
                    if path == "account" and width >= 760:
                        account_canvas = page.locator(".account-orbit canvas")
                        account_canvas.wait_for(state="visible")
                        first_frame = account_canvas.evaluate("e => e.toDataURL()")
                        page.wait_for_function("(before) => document.querySelector('.account-orbit canvas').toDataURL() !== before", arg=first_frame)
                print(f"PASS static wordmarks at {width}px {theme} without reintroducing Workbench brand", flush=True)
                page.close()
            for width in (320, 390, 1280):
                for theme in ("light", "dark"):
                    page = browser.new_page(viewport=dict(width=width, height=800), has_touch=width<500,
                                            is_mobile=width<500, reduced_motion="reduce")
                    page.add_init_script(f"localStorage.setItem('halo-theme', '{theme}')")
                    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
                    page.goto(base + "/")
                    heading = page.locator("#questions-title")
                    assert " ".join(heading.inner_text().split()) == "Before you begin."
                    summaries = page.locator(".faq-list > details > summary").all()
                    for summary in summaries:
                        collapsed = summary.evaluate("""el => {
                            const box=el.getBoundingClientRect(), style=getComputedStyle(el);
                            const text=document.createRange(); text.selectNodeContents(el);
                            const plus=getComputedStyle(el,'::after');
                            return { left:text.getBoundingClientRect().left-box.left, height:box.height,
                                padL:parseFloat(style.paddingLeft),padR:parseFloat(style.paddingRight),
                                plus:plus.content,plusWidth:plus.width,
                                gap: parseFloat(getComputedStyle(el.closest('.faq-list')).rowGap) };
                        }""")
                        assert collapsed == {"left":16, "height":collapsed["height"], "padL":16, "padR":16,
                                             "plus":'"+"',"plusWidth":"16px","gap":collapsed["gap"]}, collapsed
                        assert collapsed["height"] >= 48 and collapsed["gap"] >= 8
                        summary.focus()
                        assert summary.evaluate("el=>getComputedStyle(el).outlineStyle")== "solid"
                        summary.press("Enter")
                        answer = summary.locator("xpath=following-sibling::p")
                        assert answer.is_visible()
                        assert answer.evaluate("el=>getComputedStyle(el).paddingLeft") == "16px"
                        assert answer.evaluate("el=>getComputedStyle(el).paddingRight") == "16px"
                        assert summary.evaluate("el=>getComputedStyle(el,'::after').content") == '"−"'
                        summary.press("Space")
                        assert not answer.is_visible()
                    assert page.evaluate("innerWidth===document.documentElement.scrollWidth")
                    page.goto(f"{base}/guide.html")
                    guide = page.locator("#topic-first-run > summary")
                    guide.press("Enter")
                    assert guide.locator("..").get_attribute("open") is not None
                    assert guide.evaluate("""el=>{
                        const detail=el.parentNode.querySelector('.minimal-detail');
                        const a=getComputedStyle(el), b=getComputedStyle(detail);
                        return a.paddingLeft===b.paddingLeft && a.paddingRight===b.paddingRight &&
                            parseFloat(a.paddingLeft)>=14 && getComputedStyle(el,'::after').width==='20px';
                    }"""), (width, theme)
                    assert page.evaluate("innerWidth===document.documentElement.scrollWidth")
                    print(f"PASS homepage FAQ and unchanged Guide gutters at {width}px ({theme})", flush=True)
                    page.close()
            browser.close()
        server.shutdown()
