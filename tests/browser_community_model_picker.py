"""Desktop Workbench picker fixture. No external requests or model calls."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from browser_workbench_chat import FIXTURE, QuietHandler


def check(browser, base, width):
    page = browser.new_page(viewport={"width": width, "height": 820}, is_mobile=width<600,
                            has_touch=width<600, reduced_motion="reduce")
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();")
    page.goto(base + "/workbench.html")
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
      Object.assign(runtimeInfo,{desktop:true,local_models:[
        'dolphin-phi:2.7b-v2.6','huihui_ai/qwen3-abliterated:1.7b-v2','dolphin-phi:latest'
      ],local_model_versions:{
        'dolphin-phi:2.7b-v2.6':'sha256:aa1ef4a59a831c9b224ffc7d2312a3b3abb18d8f54ac095178e342522e3a6b7b',
        'huihui_ai/qwen3-abliterated:1.7b-v2':'sha256:6bd3771e56ee9b63548fed8e19b7a763fdcffaeae3fac9c219531b1382f5afaa',
        'dolphin-phi:latest':'sha256:c5761fc772409945787240af89a5cce01dd39dc52f1b7b80d080a1163e8dbe10',
      }});
      installLocalTaskModels(runtimeInfo.local_models);
      renderSlotControls(); syncForm();
    }""")
    page.locator("#primary-trigger").click()
    picker = page.locator("#model-results")
    dolphin = picker.get_by_role("button",name="Dolphin Phi 2.6 Community · Ollama",exact=True)
    huihui = picker.get_by_role("button",name="Huihui Qwen3 1.7B v2 Community · Ollama",exact=True)
    assert "Eric Hartford / Cognitive Computations · Matched local rebuild" in dolphin.get_attribute("title")
    assert "Huihui AI · Matched publisher release" in huihui.get_attribute("title")
    assert picker.get_by_role("button",name="dolphin-phi:latest Local",exact=True).is_visible()
    huihui.click()
    assert page.evaluate("composerPinnedId") == "ollama:huihui_ai/qwen3-abliterated:1.7b-v2"
    assert page.evaluate("calls.length") == 0
    page.locator("#goal").fill("Synthetic request")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status==='completed'")
    assert page.evaluate("calls.length===1 && calls[0].provider==='ollama' && calls[0].model==='huihui_ai/qwen3-abliterated:1.7b-v2'")
    page.close()
    print(f"PASS {width}px: exact friendly labels, no relabel by alias, original model ID dispatched")


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"), args=["--no-sandbox"])
            for width in (390, 1280):
                check(browser, f"http://127.0.0.1:{server.server_port}", width)
            browser.close()
        server.shutdown()
