"""Home opens an empty chat without sending a request."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from browser_public_release import StaticPageHandler


def check(browser, origin, width):
    page = browser.new_page(viewport={"width":width, "height":800})
    page.set_default_timeout(7000)
    draft = "Explain <example> & keep #this private.\nInclude a table."
    writes = []

    def guard(route):
        req = route.request
        if req.method != "GET":
            writes.append(req.url)
            return route.abort()
        if not req.url.startswith(origin + "/"):
            return route.abort()
        if "/api/" in req.url:
            return route.fulfill(json={"runtime":"hosted"})
        route.continue_()

    page.route("**/*", guard)
    page.goto(origin + "/")
    ring = page.locator("#home-travelling-halo")
    expect(ring.locator("canvas")).to_have_css("visibility", "visible")
    assert ring.evaluate("el => getComputedStyle(el).pointerEvents === 'none'")
    assert ring.locator("canvas").evaluate("""async canvas => {
      const start = canvas.toDataURL();
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      return canvas.toDataURL() !== start;
    }""")
    assert not page.evaluate("""() => [...document.querySelectorAll('a[href^="#"]')]
        .filter(a=>!document.getElementById(a.hash.slice(1))).map(a=>a.hash)""")
    stream = page.locator(".halo-particle-stream")
    expect(stream).to_have_count(0)
    midpoint = page.evaluate("""() => {
      const anchor = document.querySelector('.home-halo-anchor').getBoundingClientRect();
      const brand = document.querySelector('.halo-nav-brand').getBoundingClientRect();
      return Math.round(Math.max(110, anchor.top + scrollY - brand.top - 1) / 2);
    }""")
    page.evaluate("top => scrollTo({top, behavior:'instant'})", midpoint)
    expect(stream).to_have_count(1)
    assert stream.evaluate("""canvas => {
      const {data} = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height);
      return data.some((value, index) => index % 4 === 3 && value > 0);
    }""")
    page.locator("#overview").evaluate("el => el.scrollIntoView({block:'start',behavior:'instant'})")
    expect(ring).to_have_attribute("data-docked", "true")
    expect(stream).to_have_count(0)
    brand = page.locator(".halo-nav-brand").bounding_box()
    dock = ring.bounding_box()
    assert abs((dock["x"] + dock["width"]/2) - (brand["x"] + brand["width"]/2)) < 2
    assert abs(dock["y"] - brand["y"]) < 4
    page.locator(".nav-download").evaluate("el => el.click()")
    expect(page).to_have_url(origin + "/#download-for-windows")
    expect(ring).to_have_attribute("data-position", "download")
    expect(ring).to_have_css("opacity", "1")
    expect(stream).to_have_count(0)
    assert ring.locator("canvas").evaluate("""async canvas => {
      const before = canvas.toDataURL();
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      return canvas.toDataURL() !== before;
    }""")
    for question in page.locator("#questions summary").all():
        question.click()
        assert question.evaluate("el=>el.parentElement.open")
        question.press("Enter")
        assert not question.evaluate("el=>el.parentElement.open")
    page.locator(".receipt-strip [href='#routing-demo']").click()
    expect(page.locator("#dispatch")).to_be_visible()
    page.locator("#routing-demo > summary").click()
    page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
    expect(ring).to_have_attribute("data-docked", "false")
    page.emulate_media(reduced_motion="reduce")
    expect(ring.locator("canvas")).to_have_css("visibility", "hidden")
    page.evaluate("""async top => {
      scrollTo({top, behavior:'instant'});
      await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
    }""", midpoint)
    expect(stream).to_have_count(0)
    assert "halo-logo.svg" in ring.evaluate("el => getComputedStyle(el).backgroundImage")
    page.emulate_media(reduced_motion="no-preference", forced_colors="active")
    expect(ring.locator("canvas")).to_have_css("visibility", "hidden")
    expect(stream).to_have_count(0)
    page.emulate_media(reduced_motion="reduce", forced_colors="none")
    expect(page.locator(".home-start textarea")).to_have_count(0)
    page.locator("#home-workbench").click()
    expect(page).to_have_url(origin + "/workbench")
    page.wait_for_function("window.haloReady")
    expect(page.locator(".welcome img")).to_have_count(0)
    expect(page.locator("#goal")).to_have_value("")
    page.locator("#goal").fill(draft)
    assert page.evaluate("sessionStorage.getItem('halo-home-draft') === null")
    assert page.evaluate("!JSON.stringify(localStorage).includes('Explain <example>')")
    assert not writes, writes
    page.goto(origin + "/workbench")
    expect(page.locator("#goal")).to_have_value("")
    page.goto(origin + "/")
    page.reload()
    expect(page.locator("#halo-loading")).to_have_count(0)
    expect(page.locator("#home-workbench")).to_be_visible()
    page.close()
    print(f"PASS {width}px clean chat handoff")


if __name__ == "__main__":
    handler = partial(StaticPageHandler, directory=Path(__file__).resolve().parents[1] / "web")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        with pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
            for width in (320, 1280):
                check(browser, f"http://127.0.0.1:{server.server_port}", width)
        server.shutdown()
