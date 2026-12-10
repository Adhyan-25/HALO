"""Chromium regression for desktop scanning and the manual memory estimator."""
import os
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from browser_configured_model_picker import Quiet


def verify(browser, base, width, theme):
    page = browser.new_page(viewport={"width": width, "height": 900},
                            has_touch=width < 500, is_mobile=width < 500,
                            color_scheme=theme, reduced_motion="reduce")
    detection = {"cpu": "Example CPU", "ram_gb": 16,
                 "gpu": {"name": "Example GPU", "vram_gb": 12, "memory_type": "dedicated"}}
    requests = []
    desktop = True

    def route(route):
        url = route.request.url
        if not url.startswith(base + "/"):
            route.abort()
        elif url == base + "/api/relay":
            route.fulfill(json={"desktop": desktop, "runtime": "local" if desktop else "web"})
        elif url == base + "/api/desktop-hardware":
            requests.append(route.request.method)
            assert route.request.headers.get("origin") == base
            assert "example cpu" not in (route.request.post_data or "").lower()
            if detection:
                expect(page.locator("[data-local-fit-status]")).to_contain_text("Scanning this PC locally")
                route.fulfill(json={"hardware": detection})
            else:
                route.fulfill(status=503, json={})
        elif urlsplit(url).path.startswith("/api/"):
            route.fulfill(status=404, json={})
        else:
            route.continue_()

    page.route("**/*", route)
    page.set_default_timeout(5000)
    page.add_init_script("localStorage.setItem('halo-theme', " + repr(theme) + ")")
    page.goto(base + "/workbench.html#models")
    expect(page.locator("html")).to_have_attribute("data-theme", theme)
    page.get_by_text("Local model fit", exact=True).click()
    ram = page.get_by_label("System RAM (GiB)")
    gpu = page.get_by_role("combobox", name="Graphics memory", exact=True)
    vram = page.get_by_label("Dedicated VRAM (GiB)")
    context = page.get_by_role("combobox", name="Context window", exact=True)
    estimate = page.get_by_role("button", name="Estimate fit", exact=True)
    scan = page.get_by_role("button", name="Scan this PC", exact=True)
    status = page.locator("[data-local-fit-status]")
    profile = page.locator("[data-detected-profile]")
    page.get_by_text("Enter hardware manually", exact=True).click()
    expect(ram).to_be_visible()
    expect(vram).to_be_disabled()
    estimate.click()
    expect(status).to_contain_text("No model recommendation")
    assert not requests, "Manual estimate triggered a scan"
    if os.getenv("HALO_SCAN_SCREENSHOTS"):
        page.locator("[data-halo-local-fit]").screenshot(path=f"/tmp/halo-scan-ready-{width}.png")
    scan.focus()
    scan.press("Enter")
    expect(ram).to_have_value("16")
    expect(gpu).to_have_value("dedicated")
    expect(vram).to_have_value("12")
    expect(scan).to_be_focused()
    expect(profile).to_contain_text("CPU: Example CPU · RAM: 16 GiB · GPU: Example GPU · Dedicated VRAM: 12 GiB")
    expect(status).to_contain_text("Suggested starting model: qwen2.5:14b.")
    assert page.evaluate("innerWidth === document.documentElement.scrollWidth")
    if os.getenv("HALO_SCAN_SCREENSHOTS"):
        page.locator("[data-halo-local-fit]").screenshot(path=f"/tmp/halo-scan-{width}.png")

    vram.fill("4")
    context.select_option("2048")
    estimate.click()
    expect(status).to_contain_text("Suggested starting model: qwen2.5:3b.")
    detection = {"cpu": None, "ram_gb": None, "gpu": {"vram_gb": None, "name": "Integrated", "memory_type": "shared"}}
    scan.click()
    expect(vram).to_have_value("4")
    expect(gpu).to_have_value("dedicated")
    expect(profile).to_contain_text("RAM: unknown")
    expect(profile).to_contain_text("shared graphics")
    gpu.select_option("unknown")
    scan.click()
    expect(gpu).to_have_value("shared")
    expect(vram).to_be_disabled()
    expect(status).to_contain_text("Shared graphics memory is not counted")
    detection = None
    scan.click()
    expect(status).to_contain_text("Enter known memory manually")
    expect(profile).to_be_hidden()
    expect(page.locator("[data-local-fit-results] li")).to_have_count(0)
    assert requests == ["POST"] * 4
    assert page.evaluate("innerWidth === document.documentElement.scrollWidth")
    if os.getenv("HALO_SCAN_SCREENSHOTS"):
        page.locator("[data-halo-local-fit]").screenshot(path=f"/tmp/halo-scan-fallback-{width}.png")
    desktop = False
    page.reload()
    page.get_by_text("Local model fit", exact=True).click()
    expect(scan).to_be_hidden()
    expect(estimate).to_be_visible()
    expect(page.locator("#runtime-pill")).to_have_text("Web Studio")
    assert len(requests) == 4, "Hosted page called the hardware API"
    page.close()


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as p:
                with p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"]) as browser:
                    for width, theme in ((390, "dark"), (1440, "light")):
                        verify(browser, base, width, theme)
                        print(f"PASS local fit at {width}px ({theme})", flush=True)
        finally:
            server.shutdown()
