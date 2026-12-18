"""Loopback Workbench regression and synthetic Send-to-dispatch benchmark."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
from statistics import median
from threading import Thread

from playwright.sync_api import sync_playwright

from browser_workbench_chat import FIXTURE, QuietHandler


def verify(browser, base, check):
    page = browser.new_page(viewport={"width": 1280, "height": 850}, reduced_motion="reduce")
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();")
    page.goto(base + "/workbench.html")
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    page.evaluate(r"""() => {
      installLocalTaskModels(['fixture:latest']);
      routingPool['ollama:fixture:latest']={enabled:true};
      selectedSlots.primary='ollama:fixture:latest';
      pickComposerRoute('ollama:fixture:latest');
      if (!composerPinnedId) throw Error("Expected a pinned fixture");
      activeChatId = "fixture-thread";
      activeChatTitle = "Fixture thread";
      const rich = "## Markdown answer\n\n" +
        Array.from({length: 16}, (_, i) => '**Item ' + i + '**. Text with a [link](https://example.com), a ' +
          'quantity, and an expression \\(x^2 + ' + i + '\\).\n\n').join("");
      chatTurns = Array.from({length:19}, (_, i) => ({
        id:"fixture-"+i, goal:"Prior prompt "+i, answer:rich+" #"+i, source:"Fixture",
      }));
      paintEarlierTurns(chatTurns.slice(0,-1));
      const parse = answerMarkdown.render;
      let sample;
      answerMarkdown.render = function(source, ...args) {
        if (sample) sample.parses++;
        return parse.call(this, source, ...args);
      };
      window.priorMetrics = [];
      form.addEventListener("submit", () => {
        const row = sample = {start:performance.now(), parses:0};
        window.priorMetrics.push(row);
        requestAnimationFrame(() => requestAnimationFrame(() => {
          row.paintOpportunityMs = performance.now() - row.start;
        }));
      }, {capture:true});
      const fetchFixture = window.fetch;
      window.fetch = (url, options) => {
        if (url === '/api/relay' && options?.method === 'POST') {
          if (sample) {
            sample.dispatchMs = performance.now() - sample.start;
            sample = null;
          }
          // Allow initial Workbench paint before returning the canned reply.
          return new Promise(resolve => setTimeout(() => resolve(fetchFixture(url, options)), 100));
        }
        return fetchFixture(url, options);
      };
    }""")
    page.locator("#previous-turns math").first.wait_for(state="attached")
    page.evaluate("""() => window.retainedTurn =
      [...document.querySelectorAll('#previous-turns .previous-turn')].find(node=>node.textContent.includes('Prior prompt 8'))""")
    for i in range(7):
        page.locator("#goal").fill(f"Follow-up {i}")
        page.locator("#run-button").click()
        page.wait_for_function("!busy && selectedRun?.status === 'completed'")
    page.wait_for_function("priorMetrics.length === 7 && priorMetrics.every(row => row.paintOpportunityMs != null)")
    samples = page.evaluate("priorMetrics")
    print(json.dumps({"markdown_calls_before_dispatch":[x["parses"] for x in samples],
                      "median_submit_to_dispatch_ms":round(median(x["dispatchMs"] for x in samples),2),
                      "median_submit_to_next_paint_opportunity_ms":round(median(x["paintOpportunityMs"] for x in samples),2)}), flush=True)
    if check:
        assert all(row["parses"] == 1 for row in samples), samples
    if not check:
        page.close()
        return
    assert page.locator("#previous-turns .previous-turn").count() == 19
    if check:
        assert page.evaluate("retainedTurn.isConnected")
    panel = page.locator("#previous-turns")
    first_goal = panel.locator(".conversation-user-message p").first.inner_text()
    panel.locator(".prompt-edit-button").first.click()
    assert page.locator("#goal").input_value() == first_goal
    page.locator("#cancel-prompt-edit").click()
    page.evaluate("""() => {
      const turn = chatTurns[0];
      turn.answer = "A revised reply";
      turn.source = "New source";
      paintEarlierTurns(chatTurns.slice(0, -1));
    }""")
    assert panel.get_by_text("A revised reply", exact=True).is_visible()
    assert panel.get_by_text("New source", exact=True).is_visible()
    page.evaluate("""() => {
      showSavedTrace(selectedRun, [{goal:"Saved prior fixture", result:"Saved result"}]);
    }""")
    assert panel.get_by_text("Saved result", exact=True).is_visible()
    assert panel.locator(".prompt-edit-button").count() == 0
    assert not page.evaluate("retainedTurn.isConnected")
    page.evaluate("showActiveChat()")
    assert panel.get_by_text("A revised reply", exact=True).is_visible()
    page.evaluate("togglePrivateChat()")
    assert panel.is_hidden() and panel.locator(".previous-turn").count() == 0
    assert not page.evaluate("retainedTurn.isConnected")
    page.evaluate("togglePrivateChat()")
    assert panel.is_hidden()
    page.close()


if __name__ == "__main__":
    assets = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=assets)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as playwright:
            with playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
                verify(browser, f"http://127.0.0.1:{server.server_port}", not os.getenv("HALO_TURN_BENCH_ONLY"))
        server.shutdown()
