"""Optional browser regression: python tests/browser_workbench_progress.py.

Requires Playwright for Python with Chromium installed, or HALO_TEST_CHROMIUM
pointing to an existing Chromium binary. No provider credentials or network calls
are used; the Workbench assets are served from a temporary loopback server.
"""

from functools import partial
from http.server import SimpleHTTPRequestHandler
import json
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from browser_public_release import PreviewServer


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def verify(browser, base, provider, model, width, reduced_motion, fail=False, effort=None, elapsed=2400,
           theme="light", reject_first=False):
    page = browser.new_page(
        viewport={"width": width, "height": 800},
        has_touch=width <= 390,
        reduced_motion="reduce" if reduced_motion else "no-preference",
    )
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    fixtures = """
    ({id, provider, theme}) => {
      localStorage.setItem("halo-theme", theme);
      localStorage.setItem('halo.routing.pool.v1', JSON.stringify({[id]:{enabled:true}}));
      window.pendingCalls = [];
      window.fixtureClock = 1000;
      Object.defineProperty(performance, "now", {value: () => window.fixtureClock});
      const originalFetch = window.fetch;
      const json = (data, status = 200) =>
        new Response(JSON.stringify(data), {status, headers:{'Content-Type':'application/json'}});
      window.fetch = (url, options) => {
        if (url === '/api/relay' && options?.method === 'POST') {
          if (!pendingCalls.length && options.headers["X-HALO-Stream"] === "1" && ["gemini","openrouter"].includes(provider)) {
            const stream = new ReadableStream({start(controller) {
              const send = event => controller.enqueue(new TextEncoder().encode(JSON.stringify(event)+"\\n"));
              pendingCalls.push({request:JSON.parse(options.body),send,
                finish(data) {send(data.error ? data : {result:data}); controller.close();}});
            }});
            return Promise.resolve(new Response(stream,{headers:{"Content-Type":"application/x-ndjson"}}));
          }
          return new Promise(resolve => pendingCalls.push({
            request: JSON.parse(options.body),
            finish: (data, status) => resolve(json(data, status))
          }));
        }
        if (url === '/api/relay') return Promise.resolve(json({runtime:'hosted'}));
        if (['/api/state', '/api/account', '/api/vault'].includes(url)) return Promise.resolve(json({}, 404));
        return originalFetch(url, options);
      };
    }
    """
    fixture_config = json.dumps({"id": f"{provider}:{model}", "provider": provider, "theme": theme})
    page.add_init_script(f"({fixtures})({fixture_config});")
    page.goto(f"{base}/workbench.html")
    # First-party browser-state fixture only; no real credentials or provider calls.
    page.evaluate(
        "(provider) => { providerKeyStore.set(provider, 'fixture-key'); renderSlotControls(); syncForm(); }",
        provider,
    )
    if effort:
        page.locator("#settings-open").evaluate("el => el.click()")
        page.locator("#advanced-settings > summary").click()
        page.get_by_label("Reasoning effort").select_option(effort)
        page.get_by_role("button", name="Close settings").click()
    page.locator("#goal").fill("Hi")
    page.locator("#run-button").click()
    page.wait_for_function("pendingCalls.length === 1")
    assert page.evaluate("pendingCalls[0].request.provider") == provider
    assert page.evaluate("pendingCalls[0].request.api_key") == "fixture-key"
    assert page.evaluate("pendingCalls[0].request.stage") == "solve"
    assert page.evaluate("pendingCalls[0].request.reasoning_effort ?? null") == effort
    assert page.get_by_text("Draft the answer", exact=True).is_visible()
    assert page.locator("#crt-rail").get_by_text("Smart routing", exact=True).is_visible()
    assert model in page.locator('[aria-current="step"] .workflow-step-note').inner_text()
    assert page.locator(".workflow-step:visible").count() == 1
    assert page.locator(".worked-duration").count() == 0
    assert page.locator(".workflow-terminal-word").count() > 3
    expected_animation = "none" if reduced_motion else "workflow-terminal-type"
    assert page.locator(".workflow-terminal-word").first.evaluate(
        "el => getComputedStyle(el).animationName") == expected_animation
    if reduced_motion:
        assert page.locator(".workflow-step-icon").evaluate("el => getComputedStyle(el).animationName") == "none"

    if provider in ("gemini","openrouter"):
        page.evaluate("""pendingCalls[0].send({delta:'{"answer":"Hi!'})""")
        page.locator(".assistant-content").get_by_text("Hi!", exact=True).wait_for(timeout=5000)
        assert page.evaluate("busy && !selectedRun")
    if fail:
        page.evaluate("(ms) => { window.fixtureClock += ms; }", elapsed)
        page.evaluate("pendingCalls[0].finish({error:'Fixture provider unavailable.'}, 503)")
        page.locator(".result-ticket .step-error").wait_for()
        assert page.locator(".assistant-content").count() == 0
        assert page.evaluate("pendingCalls.length") == 1
    else:
        page.evaluate(
            """model => pendingCalls[0].finish({model,input_tokens:15,output_tokens:12,
                text:JSON.stringify({answer:'Hi! How can I help?',handoff:'Greeting'})})""", model)
        page.wait_for_function("pendingCalls.length === 2")
        assert page.evaluate("pendingCalls[1].request.stage") == "assess"
        assert page.evaluate("pendingCalls[1].request.reasoning_effort ?? null") == effort
        assert page.get_by_text("Check the draft", exact=True).is_visible()
        assert page.get_by_text("Draft the answer", exact=True).is_visible()
        assert page.locator(".workflow-step:visible").count() == 2
        assert page.locator('[aria-current="step"]').count() == 1
        assert page.locator(".workflow-step").first.get_attribute("data-state") == "ok"
        page.evaluate("(ms) => { window.fixtureClock += ms; }", elapsed)
        page.evaluate(
            """({model, reject}) => pendingCalls[1].finish({model,input_tokens:16,output_tokens:10,
                text:JSON.stringify({passed:!reject,explanation:reject?'Missing greeting.':'Greeting fits.',
                    issues:reject?['Missing greeting.']:[]})})""", {"model": model, "reject": reject_first})
        if reject_first:
            page.wait_for_function("pendingCalls.length === 3")
            page.evaluate(
                """model => pendingCalls[2].finish({model,input_tokens:15,output_tokens:12,
                    text:JSON.stringify({answer:'Hi! How can I help?',handoff:'Greeting'})})""", model)
            page.wait_for_function("pendingCalls.length === 4")
            page.evaluate(
                """model => pendingCalls[3].finish({model,input_tokens:16,output_tokens:10,
                    text:JSON.stringify({passed:true,explanation:'Greeting fits.',issues:[]})})""", model)
        page.locator(".assistant-content").get_by_text("Hi! How can I help?").wait_for()
        assert page.evaluate("pendingCalls.length") == (4 if reject_first else 2)

    assert not page.locator("#crt-rail").is_visible()
    details = page.locator(".run-explanation")
    summary = details.locator(":scope > summary")
    summary.wait_for()
    seconds = elapsed // 1000
    duration = ("less than 1 sec" if seconds < 1 else f"{seconds} sec"
                if seconds < 60 else f"{seconds // 60} min {seconds % 60} sec")
    assert summary.inner_text() == ("Stopped after " if fail else "Worked for ") + duration
    assert details.count() == 1
    assert details.evaluate("el => el.nextElementSibling.matches('.result-ticket')")
    assert details.locator(".trace-step").count() == page.evaluate("selectedRun.steps.length")
    assert (details.get_attribute("open") is not None) is fail
    assert details.locator(".trace-step").first.is_visible() is fail
    summary.focus()
    if not fail:
        summary.press("Enter")
        assert details.get_attribute("open") is not None
    summary.press("Enter")
    assert details.get_attribute("open") is None
    summary.press("Enter")
    assert details.get_attribute("open") is not None
    label = "Draft attempt failed" if fail else "Drafted the answer"
    assert details.get_by_text(label, exact=True).first.is_visible()
    if not fail:
        assert details.get_by_text("Checked the draft", exact=True).is_visible()
    assert details.locator(".trace-step[open]").count() == 0
    assert details.locator(".run-diagnostics[open]").count() == 0
    assert details.locator(".trace-step").first.evaluate(
        "el => getComputedStyle(el).borderTopWidth === '0px' && getComputedStyle(el).boxShadow === 'none'"
    )
    assert not details.get_by_text("Inspect raw JSON output", exact=True).count()
    assert not details.get_by_text("Inspect model prompt", exact=True).count()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert page.locator("html").get_attribute("data-theme") == theme
    if reject_first:
        rejected = details.locator(".trace-step[data-state=rejected]")
        assert rejected.count() == 2
        assert rejected.get_by_text("Draft did not pass the check", exact=True).is_visible()
        assert not rejected.get_by_text("Missing greeting.", exact=True).is_visible()
        rejected.get_by_text("Draft did not pass the check", exact=True).click()
        assert rejected.get_by_text("Missing greeting.", exact=True).is_visible()
    if fail:
        assert page.locator(".result-ticket .step-error").inner_text().strip()
        failure = details.locator(".trace-step[data-state=failed]").first
        failure.locator(":scope > summary").click()
        assert "Fixture provider unavailable." in failure.locator(".step-info").inner_text()
    if theme == "dark":
        page.evaluate("showSavedTrace({...selectedRun,id:selectedRun.id + '-archived'})")
        assert details.locator(":scope > summary").inner_text() == "How this ran"
        assert details.get_attribute("open") is None
        assert details.evaluate("el => el.previousElementSibling.matches('.result-ticket')")
    if provider == "groq" and not fail:
        page.evaluate("navigate('models')")
        page.get_by_text("Developer diagnostics", exact=True).click()
        page.get_by_role("link", name="Check harness compatibility").click()
        page.get_by_text("Harness contract passed", exact=True).wait_for()
        assert page.evaluate("""() => {
            const snapshot = sessionStorage.getItem('halo.harness.entries.v1');
            return snapshot.includes('workbench-contract') && !snapshot.includes('Greeting')
                && !snapshot.includes('fixture-key') && !snapshot.includes('How can I help');
        }""")
    page.close()
    print(f"PASS {provider} {width}px {'provider failure' if fail else 'Hi'}")


def verify_local_request_events(browser, base, fail):
    page = browser.new_page(viewport={"width": 390, "height": 800})
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    page.add_init_script("""
    const originalFetch = window.fetch;
    const json = data => new Response(JSON.stringify(data), {headers:{"Content-Type":"application/json"}});
    window.fetch = (url, options) => {
      if (url === "/api/relay" && options?.method === "POST") {
        window.fixtureHeaders = options.headers;
        const stream = new ReadableStream({start(controller) { window.fixtureEvents = controller; }});
        return Promise.resolve(new Response(stream, {headers:{"Content-Type":"application/x-ndjson"}}));
      }
      if (url === "/api/relay") return Promise.resolve(json({runtime:"local", local_model:"qwen3:4b", local_models:["qwen3:4b"]}));
      if (url === "/api/state") return Promise.resolve(json({settings:{local_model:"qwen3:4b"},runs:[]}));
      if (url === "/api/account" || url === "/api/vault" || url === "/api/record") return Promise.resolve(json({}));
      return originalFetch(url, options);
    };
    window.fixtureEvent = event => fixtureEvents.enqueue(new TextEncoder().encode(JSON.stringify(event)+"\\n"));
    """)
    page.goto(f"{base}/workbench.html")
    page.wait_for_function("runtimeInfo.local_models?.includes('qwen3:4b')")
    page.evaluate("""() => {
      selectedSlots.primary = "ollama:qwen3:4b";
      routingPool["ollama:qwen3:4b"] = {enabled:true};
      renderSlotControls();
      syncForm();
    }""")
    page.locator("#goal").fill("hi")
    page.locator("#run-button").click()
    page.wait_for_function("window.fixtureHeaders?.Accept === 'application/x-ndjson'")
    page.evaluate("""() => {
      fixtureEvent({phase:"accepted"});
      fixtureEvent({phase:"connecting"});
    }""")
    rail = page.locator("#crt-rail")
    rail.get_by_text("Connecting to Ollama", exact=True).wait_for()
    assert rail.get_by_text("Connected to Ollama", exact=True).count() == 0
    if fail:
        page.evaluate("""fixtureEvent({error:"Could not connect to Ollama. Check that the local Ollama service is running."})""")
        page.locator(".result-ticket .step-error").get_by_text("Could not connect to Ollama", exact=False).wait_for()
    else:
        page.evaluate("""() => {
          for (const phase of ["connected","sending","waiting"]) fixtureEvent({phase});
        }""")
        rail.get_by_text("Waiting for Ollama’s response", exact=True).wait_for()
        assert rail.get_by_text("Connected to Ollama", exact=True).is_visible()
        assert not page.locator(".assistant-content").count()
        page.evaluate("""() => {
          fixtureEvent({phase:"receiving"});
          fixtureEvent({delta:'{"ans'});
          fixtureEvent({delta:'wer":"Hel'});
        }""")
        assert page.evaluate("fixtureHeaders['X-HALO-Stream']") == "1"
        page.locator(".assistant-content").get_by_text("Hel", exact=True).wait_for(timeout=5000)
        page.evaluate("""fixtureEvent({delta:'lo!","handoff":"Private detail"}'})""")
        page.locator(".assistant-content").get_by_text("Hello!", exact=True).wait_for(timeout=5000)
        assert "Private detail" not in page.locator("#trace").inner_text()
        page.evaluate("""() => {
          fixtureEvent({result:{model:"qwen3:4b",text:JSON.stringify({answer:"Hello!",handoff:"Greeting"})}});
        }""")
        page.locator(".assistant-content").get_by_text("Hello!", exact=True).wait_for()
    details = page.locator(".run-explanation")
    assert (details.get_attribute("open") is not None) is fail
    if not fail:
        details.locator(":scope > summary").click()
    trace = details.locator(".trace-step").first
    trace.locator(":scope > summary").click()
    trace.get_by_text("Connecting to Ollama", exact=True).wait_for()
    assert bool(trace.get_by_text("Connected to Ollama", exact=True).count()) is not fail
    page.close()


def verify_stop(browser, base, early, plain=False):
    page = browser.new_page(viewport={"width":390,"height":820})
    page.set_default_timeout(8000)
    page.add_init_script("""
      localStorage.setItem('halo.routing.pool.v1',JSON.stringify({"gemini:gemini-2.5-flash-lite":{enabled:true}}));
      const original = window.fetch;
      window.attempts = 0;
      window.fetch = (url, opts) => {
        if (url === '/api/relay' && opts?.method === "POST") {
          attempts++;
          window.requestSignal = opts.signal;
          const body = new ReadableStream({
            start(controller) {
              window.nextPart = delta => controller.enqueue(new TextEncoder().encode(JSON.stringify({delta})+"\\n"));
            },
            cancel(){window.cancelled = true;}
          });
          return Promise.resolve(new Response(body,{headers:{"Content-Type":"application/x-ndjson"}}));
        }
        if (url === '/api/relay') return Promise.resolve(Response.json({runtime:'hosted'}));
        if (url.startsWith('/api/')) return Promise.resolve(Response.json({}, {status:404}));
        return original(url,opts);
      };
    """)
    page.goto(base+"/workbench.html")
    page.evaluate("()=>{providerKeyStore.set('gemini','fixture-key'); renderSlotControls(); syncForm();}")
    if plain:
        page.evaluate("pickComposerRoute('gemini:gemini-2.5-flash-lite')")
        assert page.evaluate("composerPinnedId === 'gemini:gemini-2.5-flash-lite'")
    page.locator("#goal").fill("Hi")
    page.locator("#run-button").click()
    page.wait_for_function("window.attempts===1")
    stop = page.get_by_role("button",name="Stop generating",exact=True)
    assert stop.is_visible() and not page.locator("#run-button").is_visible()
    expected = "" if early else "Keep this"
    if plain:
        # Measure text handed to DOM mutations, not a noisy wall-clock threshold.
        stats = page.evaluate("""async () => {
          let written = 0;
          const setter = Object.getOwnPropertyDescriptor(Node.prototype, "textContent");
          Object.defineProperty(Node.prototype, "textContent", {...setter, set(value) {
            if (this.matches?.(".assistant-content")) written += value.length;
            setter.set.call(this, value);
          }});
          const append = CharacterData.prototype.appendData;
          CharacterData.prototype.appendData = function(value) {
            if (this.parentElement?.matches(".assistant-content")) written += value.length;
            return append.call(this, value);
          };
          // Creating a Text node with an initial string writes that first
          // frame when it is appended, without calling appendData/textContent.
          const appendNodes = Element.prototype.append;
          Element.prototype.append = function(...nodes) {
            if (this.matches(".assistant-content")) {
              for (const node of nodes) if (node instanceof Text) written += node.data.length;
            }
            return appendNodes.apply(this, nodes);
          };
          const chunk = "abcdefgh".repeat(12);
          const preview = () => document.querySelector('[aria-label="Generating reply"] .assistant-content');
          const deadline = performance.now() + 10000;
          let first, stable = true;
          for (let i = 1; i <= 64; i++) {
            nextPart(chunk);
            while (preview()?.textContent.length !== i * chunk.length) {
              if (performance.now() > deadline) throw Error("Preview did not paint");
              await new Promise(requestAnimationFrame);
            }
            first ??= preview().firstChild;
            stable &&= first === preview().firstChild;
          }
          return {written, stable};
        }""")
        expected = "abcdefgh" * 12 * 64
        print("Pinned streaming DOM-write units:", stats["written"], flush=True)
        assert stats == {"written":len(expected), "stable":True}, stats
        # A trace refresh can detach the preview while tokens are still arriving.
        page.evaluate("""() => {
          document.querySelector('[aria-label="Generating reply"]').remove();
          nextPart(" end");
        }""")
        expected += " end"
        page.wait_for_function("text => document.querySelector('[aria-label=\"Generating reply\"] .assistant-content')?.textContent === text", arg=expected)
    elif not early:
        # The adaptive route streams JSON. Neither incremental escapes nor a
        # leading/trailing handoff should change the visible or saved answer.
        page.evaluate("""nextPart('{"handoff":"private draft","answer":"Keep this' + String.fromCharCode(92) + 'uD83D')""")
        answer = page.locator('[aria-label="Generating reply"] .assistant-content')
        answer.get_by_text("Keep this", exact=True).wait_for()
        page.evaluate("""() => { window.firstPreviewText = document.querySelector('[aria-label="Generating reply"] .assistant-content').firstChild;
            nextPart(String.fromCharCode(92) + 'uDE00","internal":"never show"}'); }""")
        expected = "Keep this😀"
        answer.get_by_text(expected, exact=True).wait_for()
        assert answer.evaluate("(el) => el.firstChild === window.firstPreviewText")
        assert "private draft" not in page.locator("#trace").inner_text()
        assert "never show" not in page.locator("#trace").inner_text()
    stop.click()
    page.wait_for_function("!busy && selectedRun?.stopped")
    assert page.evaluate("attempts===1 && requestSignal.aborted && window.cancelled")
    assert page.locator("#run-button").is_enabled() and not stop.is_visible()
    assert page.evaluate("selectedRun.result===chatTurns.at(-1).answer")
    assert page.evaluate("selectedRun.result") == expected
    assert page.evaluate("loadLocalRuns().some(run=>run.stopped && run.result===selectedRun.result)")
    assert not page.locator(".step-error").count()
    assert page.get_by_role("button",name="Continue reply",exact=True).count() == int(plain and not early)
    if early:
        assert page.get_by_role("button", name="Edit and retry").is_visible()
    page.close()
    print("PASS Smart stop", "before first token" if early else "with saved answer")


def verify_recovery(browser, base, local=False):
    page = browser.new_page(viewport={"width":360,"height":800})
    page.set_default_timeout(10000)
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base+"/") else r.abort())
    page.add_init_script("window.localFixture="+json.dumps(local)+";"+r"""
      const original = window.fetch;
      window.requests = [];
      const pin=localFixture ? "ollama:qwen3:4b" : "gemini:gemini-2.5-flash-lite";
      localStorage.setItem('halo.routing.pool.v1',JSON.stringify({[pin]:{enabled:true}}));
      window.fetch = async (url,opts) => {
        if(url==='/api/relay' && opts?.method==='POST') {
          const body=JSON.parse(opts.body);
          requests.push(body);
          const delta = {delta:"Opening line. "+"Detail ".repeat(100)+"Last line."};
          const result = {result:{text:delta.delta,model:body.model,input_tokens:42,output_tokens:111,stop_reason:"output-limit"}};
          const events = requests.length===1 ? [delta,result] :
            requests.length===2 ? [{delta:"Continued once."}, {error:"Disconnected",status:502}] :
            requests.length===3 ? [{delta:"Final fragment."}] :
            requests.length===4 ? [{result:{text:"Done.", model:body.model,input_tokens:30,output_tokens:2}}] :
            [{error:"No reply",status:502}];
          return new Response(events.map(JSON.stringify).join("\n")+"\n",{headers:{"Content-Type":"application/x-ndjson"}});
        }
        if(url==='/api/relay') return Response.json(localFixture ?
          {runtime:'local', local_model:'qwen3:4b', local_models:['qwen3:4b']} : {runtime:'hosted'});
        if(url==='/api/state' && localFixture) return Response.json({settings:{local_model:"qwen3:4b"},runs:[]});
        if(url.startsWith('/api/')) return Response.json({}, {status:404});
        return original(url,opts);
      };
    """)
    page.goto(base+"/workbench.html")
    page.wait_for_function("typeof runtimeInfo !== 'undefined' && runtimeInfo.runtime === (localFixture?'local':'hosted')")
    model = "ollama:qwen3:4b" if local else "gemini:gemini-2.5-flash-lite"
    page.evaluate("""id => {
      if (!localFixture) providerKeyStore.set('gemini','fixture-key');
      renderSlotControls(); syncForm();
      pickComposerRoute(id);
    }""",model)
    assert page.evaluate("composerPinnedId") == model, (model,page.evaluate("composerPinnedId"))
    if local:
        page.evaluate("togglePrivateChat()")
    box = page.locator("#goal")
    box.fill("Describe our route.")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status==='partial'")
    resume = page.get_by_role("button",name="Continue reply",exact=True)
    answer = page.locator(".result-ticket")
    assert "Last line." in answer.inner_text() and resume.is_visible()
    assert ("Charges may apply" in answer.inner_text()) == (not local)
    box.fill("Unsent draft")
    resume.click()
    assert box.input_value()=="Unsent draft" and page.evaluate("requests.length===1")
    box.fill("")
    page.evaluate("pickComposerRoute(null)")
    resume.click()
    assert page.evaluate("requests.length===1") and box.input_value()==""
    page.evaluate("id => pickComposerRoute(id)",model)
    for count,expected in [(2,"Continued once."),(3,"Final fragment."),(4,"Done.")]:
        resume.press("Enter")
        page.wait_for_function("n=>!busy && requests.length===n",arg=count)
        assert page.evaluate("selectedRun.result")==expected
        if count < 4:
            assert "Connection interrupted" in answer.inner_text()
            if not local:
                assert page.evaluate("selectedRun.metrics.cloud_tokens===null && selectedRun.metrics.cloud_cost_usd===null")
    assert page.evaluate("""requests.every(r=>r.model===requests[0].model && r.provider===requests[0].provider) &&
        requests[1].prompt.includes('Last line.') && !requests[1].prompt.includes('Opening line.') &&
        requests[3].prompt.includes('Describe our route.') && requests[3].prompt.includes('Final fragment.')""")
    assert not resume.count()
    previous = page.locator("#previous-turns").inner_text()
    assert "length limit" in previous and previous.count("Connection interrupted") == 2
    box.fill("Second question")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status==='failed'")
    box.fill("Leave this draft")
    page.get_by_role("button",name="Edit and retry").click()
    assert box.input_value()=="Second question"
    page.locator("#cancel-prompt-edit").click()
    assert box.input_value()=="Leave this draft"
    assert page.evaluate("requests.length===5 && document.documentElement.scrollWidth<=innerWidth")
    if local:
        assert page.evaluate("!loadLocalRuns().some(r=>r.goal==='Describe our route.')")
    else:
        page.evaluate("showSavedTrace(loadLocalRuns().find(r=>r.goal==='Describe our route.'))")
        assert not resume.count() and "length limit" in answer.inner_text()
    page.close()
    print("PASS recovery", model)


if __name__ == "__main__":
    assets = Path(__file__).resolve().parents[1] / "web"
    with PreviewServer(("127.0.0.1", 0), partial(QuietHandler, directory=assets)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
                verify(browser, base, "openrouter", "openrouter/free", 390, False, elapsed=650)
                verify(browser, base, "gemini", "gemini-2.5-flash-lite", 1440, False, elapsed=72400)
                verify(browser, base, "gemini", "gemini-2.5-flash-lite", 320, True)
                verify(browser, base, "groq", "openai/gpt-oss-20b", 390, True, effort="high")
                verify(browser, base, "openrouter", "openrouter/free", 390, True, fail=True)
                verify(browser, base, "gemini", "gemini-2.5-flash-lite", 390, False, theme="dark", reject_first=True)
                verify(browser, base, "openrouter", "openrouter/free", 320, True, fail=True, theme="dark")
                verify_recovery(browser, base)
                verify_recovery(browser, base, local=True)
                verify_stop(browser, base, True)
                verify_stop(browser, base, False)
                verify_stop(browser, base, False, plain=True)
                verify_local_request_events(browser, base, fail=False)
                verify_local_request_events(browser, base, fail=True)
                print("PASS local progress milestones and connection failure")
        finally:
            server.shutdown()
            thread.join()
