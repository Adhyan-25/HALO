"""Optional Chromium regression for the Add models memory estimator."""
import os
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from browser_configured_model_picker import Quiet


def verify(browser, base, width, theme):
    page = browser.new_page(viewport={"width": width, "height": 820},
                            has_touch=width < 500, is_mobile=width < 500,
                            color_scheme=theme, reduced_motion="reduce")
    detection = {"ram_gb": 4, "gpu": {"vram_gb": 16}}
    requests = []

    def route(route):
        url = route.request.url
        if not url.startswith(base + "/"):
            route.abort()
        elif url == base + "/api/local-models":
            requests.append(route.request.method)
            route.fulfill(json={"hardware": detection})
        elif "/api/" in url:
            route.fulfill(status=404, json={})
        else:
            route.continue_()

    page.route("**/*", route)
    page.set_default_timeout(2400)
    page.add_init_script("localStorage.setItem('halo-theme', " + repr(theme) + ")")
    page.goto(base + "/workbench.html#models")
    expect(page.locator("html")).to_have_attribute("data-theme", theme)
    page.get_by_text("Local model fit", exact=True).click()
    ram = page.get_by_label("System RAM (GiB)")
    gpu = page.get_by_role("combobox", name="Graphics memory", exact=True)
    vram = page.get_by_label("Dedicated VRAM (GiB)")
    context = page.get_by_role("combobox", name="Context window", exact=True)
    estimate = page.get_by_role("button", name="Estimate fit", exact=True)
    detected = page.get_by_role("button", name="Use detected memory", exact=True)
    result = page.locator("[data-local-fit-status]")
    expect(ram).to_be_visible(timeout=1800)
    expect(vram).to_be_disabled()
    estimate.click()
    expect(result).to_contain_text("No model recommendation")
    assert not requests, "Manual estimate called the local API"

    detected.click()
    expect(ram).to_have_value("4")
    expect(gpu).to_have_value("unknown")
    expect(vram).to_have_value("")
    expect(result).to_contain_text("Dedicated GPU fit is unknown")
    assert requests == ["GET"]

    gpu.select_option("dedicated")
    vram.fill("4")
    context.select_option("2048")
    estimate.click()
    expect(result).to_contain_text("Suggested starting model: qwen2.5:3b.")
    context.select_option("16384")
    estimate.click()
    expect(result).to_contain_text("Suggested starting model: qwen2.5:1.5b.")
    detection["gpu"]["memory_type"] = "shared"
    detected.click()
    expect(detected).to_be_enabled()
    expect(vram).to_have_value("4")
    expect(gpu).to_have_value("dedicated")
    gpu.select_option("unknown")
    detected.click()
    expect(gpu).to_have_value("shared")
    expect(vram).to_be_disabled()
    expect(result).to_contain_text("Shared graphics memory is not counted")
    assert page.evaluate("innerWidth === document.documentElement.scrollWidth")
    assert requests == ["GET", "GET", "GET"]
    page.close()


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"),
                                        args=["--no-sandbox"])
            for width, theme in ((320, "light"), (390, "dark"), (1280, "light")):
                verify(browser, base, width, theme)
                print(f"PASS local fit at {width}px ({theme})", flush=True)
            browser.close()
        server.shutdown()
