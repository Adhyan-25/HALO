"""Actual HALO Workbench 429 choices. Only local pages and synthetic fetch."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from browser_workbench_chat import FIXTURE, QuietHandler


def run(browser, base, width, scope):
    page = browser.new_page(viewport={"width":width,"height":840}, is_mobile=width<600, has_touch=width<600)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();" + """
      const reply = window.fetch;
      const scope = """ + repr(scope) + """;
      window.fetch = (url, options) => {
        if (url === 'https://openrouter.ai/api/v1/models') return Promise.resolve(Response.json({data:[{
          id:'fixture/available:free', name:'Fixture free', context_length:8000,
          pricing:Object.fromEntries(['prompt','completion','request','image','audio','input_cache_read','input_cache_write','web_search','internal_reasoning'].map(k=>[k,'0'])),
          architecture:{input_modalities:['text'], output_modalities:['text']},
        }]}));
        if (url === '/api/relay' && options?.method === 'POST') {
          const input = JSON.parse(options.body);
          if (input.model === 'openrouter/free') {
            calls.push(input);
            return Promise.resolve(Response.json({
              error:'Fixture temporarily rate limited. Wait at least 30 seconds before retrying.',
              code:'OPENROUTER_THROTTLED', rate_limit_scope:scope, retry_after_seconds:30,
            }, {status:429}));
          }
        }
        return reply(url,options);
      };
    """)
    page.goto(base + "/workbench.html")
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    page.evaluate("""async () => {
      providerKeyStore.set('openrouter','fixture-key');
      installLocalTaskModels(['aaaa:cloud','fixture:latest']);
      await refreshCatalogue(true);
      noteDirectModel(getModelById(AUTO_FREE_ID));
      pickComposerRoute(AUTO_FREE_ID);
      strictZeroCostControl.checked = true;
    }""")
    page.locator("#goal").fill("Synthetic request")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status==='failed'")
    assert page.get_by_text("Wait at least 30 seconds", exact=False).count() > 0
    assert page.evaluate("calls.length===1 && calls[0].strict_zero_cost")
    use_free = page.get_by_role("button", name="Use verified free model: Fixture free")
    local = page.get_by_role("button", name="Use local model: fixture:latest")
    assert local.is_visible()
    assert not page.get_by_role("button", name="Use local model: aaaa:cloud").count()
    if scope == "upstream":
        use_free.click()
        assert page.evaluate("composerPinnedId === 'openrouter:fixture/available:free'")
    else:
        assert not use_free.count()
        local.click()
        assert page.evaluate("composerPinnedId === 'ollama:fixture:latest'")
    assert page.locator("#goal").input_value() == "Synthetic request"
    assert page.evaluate("calls.length===1 && strictZeroCostControl.checked")
    page.close()
    print(f"PASS {width}px/{scope}: no automatic send, strict mode unchanged, safe choices")


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"), args=["--no-sandbox"])
            run(browser, f"http://127.0.0.1:{server.server_port}", 390, "account")
            run(browser, f"http://127.0.0.1:{server.server_port}", 1280, "upstream")
            browser.close()
        server.shutdown()
