"""Mocked desktop flow: scan, prerequisites, approved download, cancel/retry, chat."""
import os
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from browser_configured_model_picker import Quiet

MODEL = "qwen2.5:3b"


def verify(browser, base, width):
    page = browser.new_page(viewport={"width": width, "height": 880}, reduced_motion="reduce")
    page.set_default_timeout(5000)
    state = {"running": False, "installed": False, "models": [], "free_bytes": 10_000_000_000,
             "pull": {"state": "idle"}}
    mutations = []

    def route(req):
        url = urlsplit(req.request.url)
        path = url.path
        if not req.request.url.startswith(base + "/"):
            return req.abort()
        if path == "/api/relay" and req.request.method == "POST":
            return req.fulfill(status=503, json={"error":"Model could not load"})
        if path == "/api/relay":
            return req.fulfill(json={"runtime": "local", "desktop": True, "local_models": []})
        if path == "/api/desktop-hardware":
            return req.fulfill(json={"hardware": {"cpu": "Example CPU", "ram_gb": 8, "gpu": None}})
        if path == "/api/local-models/setup":
            assert req.request.headers.get("x-halo-setup") == "1"
            return req.fulfill(json=state)
        if path == "/api/local-models/start":
            assert req.request.post_data_json == {}
            assert req.request.headers["x-halo-setup"] == "1"
            mutations.append("start")
            state["running"] = True
            return req.fulfill(json={"running": True})
        if path == "/api/local-models/pull":
            assert req.request.post_data_json == {"model": MODEL}
            mutations.append("pull")
            state["pull"] = {"state": "pulling", "model": MODEL, "total": 200, "completed": 50}
            return req.fulfill(json=state["pull"])
        if path == "/api/local-models/cancel":
            assert req.request.post_data_json == {}
            mutations.append("cancel")
            state["pull"] = {"state": "canceled", "model": MODEL}
            return req.fulfill(json=state["pull"])
        if path == "/api/models":
            return req.fulfill(json={"local_model": MODEL, "local_models": state["models"]})
        if path.startswith("/api/"):
            return req.fulfill(status=404, json={})
        return req.continue_()

    page.route("**/*", route)
    page.goto(base + "/workbench.html#models")
    browse = page.locator("#library-download")
    state["installed"] = True
    browse.click()
    picker = page.locator("[data-download-choice]")
    expect(picker.locator("option")).to_have_count(8)
    expect(page.locator("[data-model-download]")).to_be_visible()
    assert mutations == ["start"]
    picker.select_option("gemma3:270m")
    expect(page.locator("[data-model-download]")).to_contain_text("292 MB")
    browse.click()
    page.locator("#library-search").fill("deepseek-r1:7b")
    page.get_by_role("button", name="Download · 4.7 GB · DeepSeek R1 7B").click()
    expect(picker).to_have_value("deepseek-r1:7b")
    expect(page.locator("[data-model-download]")).to_contain_text("4.7 GB")
    assert mutations == ["start"]
    browse.click()
    state.update(running=False, installed=False)
    mutations.clear()
    page.get_by_text("Local model fit", exact=True).click()
    scan = page.get_by_role("button", name="Scan this PC", exact=True)
    expect(page.locator("[data-manual-fit]")).not_to_have_attribute("open", "")
    scan.press("Enter")
    get_ollama = page.get_by_role("link", name="Get Ollama for Windows", exact=True)
    expect(get_ollama).to_have_attribute("href", "https://ollama.com/download/windows")
    assert mutations == []
    state.update(running=True, installed=True, free_bytes=1_000_000_000)
    recheck = page.get_by_role("button", name="Check again", exact=True)
    recheck.click()
    expect(page.locator("[data-model-setup-status]")).to_contain_text("Free up some space")
    state.update(free_bytes=2_100_000_000)
    scan.click()
    expect(picker).to_have_value("qwen2.5:1.5b")
    expect(page.locator("[data-fit-reason]")).to_contain_text("GiB RAM")
    picker.select_option(MODEL)
    smaller = page.locator("[data-smaller-model]")
    expect(smaller).to_contain_text("1.5B")
    assert mutations == []
    state.update(free_bytes=10_000_000_000)
    recheck.click()
    download = page.get_by_role("button", name="Download model (about 1.9 GB)", exact=True)
    expect(download).to_be_visible()
    assert mutations == []
    download.press("Enter")
    expect(page.get_by_role("progressbar")).to_have_attribute("value", "50")
    page.get_by_role("button", name="Cancel download", exact=True).click()
    expect(page.locator("[data-model-setup-status]")).to_contain_text("Download canceled")
    download.click()
    expect(page.get_by_role("progressbar")).to_be_visible()
    state.update(models=[MODEL], pull={"state": "done", "model": MODEL})
    use_model = page.get_by_role("button", name="Use in Workbench", exact=True)
    expect(use_model).to_be_visible()
    assert page.evaluate("selectedSlots.primary") is None
    use_model.click()
    page.wait_for_function("location.hash === '#workbench'")
    expect(page.locator("#goal")).to_be_focused()
    assert page.evaluate("selectedSlots.primary") == "ollama:" + MODEL
    assert page.evaluate("composerPinnedId") == "ollama:" + MODEL
    page.locator("#goal").fill("Keep this draft after the failed load")
    page.locator("#run-button").click()
    retry = page.get_by_role("button",name="Check smaller model",exact=False)
    expect(retry).to_be_visible()
    page.wait_for_function("!busy")
    retry.click()
    expect(picker).to_have_value("llama3.2:1b")
    expect(page.locator("#goal")).to_have_value("Keep this draft after the failed load")
    assert mutations == ["pull", "cancel", "pull"]
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    print(f"PASS guided model setup at {width}px", flush=True)
    page.close()


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                with p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM") or None, args=["--no-sandbox"]) as browser:
                    for width in (390, 1440):
                        verify(browser, f"http://127.0.0.1:{server.server_port}", width)
        finally:
            server.shutdown()
