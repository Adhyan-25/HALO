"""Connecting a provider should make chat usable without modifying Smart routing."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from browser_workbench_chat import FIXTURE, QuietHandler


def check(browser, base, width, provider, strict, saved=False):
    page = browser.new_page(viewport={"width": width, "height": 850}, reduced_motion="reduce",
                            has_touch=width < 600, is_mobile=width < 600)
    page.set_default_timeout(10000)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    setup = """(() => {
      const previous = window.fetch;
      window.fetch = (url, opts) => {
        if (SAVED && url === '/api/relay' && opts?.method !== 'POST') {
          return Promise.resolve(Response.json({runtime:'local',desktop:true,local_models:['fixture:latest']}));
        }
        if (SAVED && url === '/api/provider-credentials') {
          return Promise.resolve(Response.json({keys:{gemini:'fixture-gemini',openrouter:'fixture-openrouter'}}));
        }
        if (url === '/api/relay' && opts?.method === 'POST' &&
            JSON.parse(opts.body).action === 'validate_openrouter_key') {
          return Promise.resolve(new Response('{"state":"validated"}',{headers:{'Content-Type':'application/json'}}));
        }
        return previous(url, opts);
      };
    })();""".replace("SAVED", str(saved).lower())
    page.add_init_script("(" + FIXTURE + ")();" + setup)
    page.goto(base + "/workbench.html")
    page.wait_for_function("() => runtimeInfo.runtime === 'local'")
    if saved:
        page.wait_for_function("""() => configuredComposerModels().some(model=>model.id==='gemini:gemini-2.5-flash')
            && configuredComposerModels().some(model=>model.id==='openrouter:openrouter/free')""")
        assert page.evaluate("taskModels('adaptive').every(model=>!model.isCloud)")
        assert page.evaluate("composerPinnedId === null && calls.length === 0")
        page.close()
        print(f"PASS {width}px saved Windows providers selectable without automatic routing")
        return
    page.evaluate("""(strict) => {
      strictZeroCostControl.checked = strict;
      routingPool['ollama:fixture:latest']={enabled:true};
      selectedSlots.primary='ollama:fixture:latest';
      openProviderDialog("gemini");
    }""", strict)
    if provider == "openrouter":
        page.get_by_role("tab", name="OpenRouter", exact=True).click()
        page.get_by_label("OpenRouter API key").fill("fixture-not-a-real-key")
        model = "openrouter/free"
    else:
        page.get_by_label("Google Gemini API key").fill("fixture-not-a-real-key")
        model = "gemini-3.5-flash-lite"
    page.get_by_role("button", name="Connect", exact=True).click()
    if strict and provider == "gemini":
        page.get_by_text("Key connected. Strict Zero Cost blocks this model.", exact=True).wait_for()
        assert page.evaluate("strictZeroCostControl.checked && composerPinnedId === null")
    else:
        page.locator("#providers").wait_for(state="hidden")
        page.wait_for_function("id => composerPinnedId === id && document.activeElement.id === 'goal'", arg=provider+":"+model)
        assert page.evaluate("id => !taskModels('adaptive').some(m=>m.id===id)", provider+":"+model)
        assert page.evaluate("calls.length") == 0
        page.locator("#goal").fill("Synthetic first question")
        page.locator("#run-button").click()
        page.wait_for_function("() => !busy && selectedRun?.status === 'completed'")
        assert page.evaluate("id => calls.length === 1 && calls[0].model === id", model)
        if provider == "openrouter":
            assert page.evaluate("calls[0].strict_zero_cost === true")
    page.close()
    print(f"PASS {width}px {provider} strict={strict}")


if __name__ == "__main__":
    assets = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=assets)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            for width in (390, 1440):
                for provider, strict in (("gemini", False), ("gemini", True), ("openrouter", False)):
                    check(browser, f"http://127.0.0.1:{server.server_port}", width, provider, strict)
                check(browser, f"http://127.0.0.1:{server.server_port}", width, "gemini", False, saved=True)
            browser.close()
        server.shutdown()
