"""Actual Workbench dispatch: local history must be current, but cloud-only runs need no inventory."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from browser_workbench_chat import FIXTURE, QuietHandler


def run(browser, origin, provider, inventory_ok, cancel=False):
    page = browser.new_page()
    try:
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
        page.add_init_script("(" + FIXTURE + ")();")
        page.goto(origin + "/workbench.html")
        page.wait_for_function("runtimeInfo.runtime === 'local'")
        page.evaluate("""([provider, inventoryOK, cancel]) => {
          runtimeInfo.local_model_versions = {'fixture:latest':'sha256:' + 'a'.repeat(64)};
          runtimeInfo.magnitude_models = [{id:'local:fixture', name:'Magnitude fixture', context:2048}];
          installLocalTaskModels(['fixture:latest']);
          providerKeyStore.set('gemini','fixture-key');
          const id = {ollama:'ollama:fixture:latest', magnitude:'magnitude:local:fixture',gemini:'gemini:gemini-2.5-pro'}[provider];
          routingPool[id] = {enabled:true};
          pickComposerRoute(id);
          routingPrefs.save({...routingPrefs.get(), learn:true});
          const next = window.fetch;
          window.probes = [];
          window.fetch = async (url, opts) => {
            if (url === '/api/models' || url === '/api/models?scope=ollama-versions') {
              window.probes.push(url);
              if (cancel) return new Promise((_resolve, reject) => {
                const stopped = () => {window.digestCanceled = true; reject(opts.signal.reason);};
                if (opts.signal.aborted) stopped();
                else opts.signal.addEventListener('abort', stopped, {once:true});
              });
              // The full inventory blocks on a second engine; version-only checks do not.
              if (url === '/api/models') await new Promise(done => setTimeout(done, 150));
              return new Response(JSON.stringify({local_model_versions:{'fixture:latest':'sha256:'+'b'.repeat(64)}}),
                                  {status:inventoryOK?200:503});
            }
            if (url === '/api/relay' && opts?.method === 'POST') window.dispatched = performance.now();
            return next(url,opts);
          };
          document.querySelector('#run-button').addEventListener('click', () => {window.sent=performance.now();}, {capture:true});
        }""", [provider, inventory_ok, cancel])
        page.locator("#goal").fill("A fixture question.")
        page.locator("#run-button").click()
        if cancel:
            page.wait_for_function("probes.length === 1")
            page.locator("#stop-generating").click()
            page.wait_for_function("!busy")
            assert page.evaluate("digestCanceled && !calls.length")
            return None
        page.wait_for_function("!busy && selectedRun?.status === 'completed'")
        probes, actual, version, elapsed = page.evaluate(
            "[probes, calls[0].provider, calls[0].expected_local_digest ?? null, Math.round(dispatched-sent)]")
        print(f"{provider} / inventory {inventory_ok}: {len(probes)} probes, {elapsed} ms to mocked dispatch", flush=True)
        assert page.evaluate("calls.length") == 1 and actual == provider
        assert version == ("sha256:" + "b" * 64 if provider == "ollama" and inventory_ok else None)
        assert probes == (["/api/models?scope=ollama-versions"] if provider == "ollama" else [])
        return elapsed
    finally:
        page.close()


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            for provider, success in [("ollama", True), ("ollama", False), ("gemini", True), ("magnitude", True)]:
                run(browser, f"http://127.0.0.1:{server.server_port}", provider, success)
            run(browser, f"http://127.0.0.1:{server.server_port}", "ollama", True, cancel=True)
            browser.close()
        server.shutdown()
