"""Optional Chromium fixture for chat continuity and privacy boundaries; no live model calls."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

FIXTURE = """
() => {
  window.calls = [];
  const original = window.fetch;
  const json = data => new Response(JSON.stringify(data),{headers:{'Content-Type':'application/json'}});
  window.fetch = (url, options) => {
    if (url !== '/api/relay') {
      if (['/api/state','/api/account','/api/vault','/api/models','/api/record'].includes(url))
        return Promise.resolve(json({}));
      return original(url, options);
    }
    if (options?.method !== 'POST')
      return Promise.resolve(json({runtime:'local',local_models:['fixture:latest'],local_model:'fixture:latest'}));
    const request = JSON.parse(options.body);
    calls.push(request);
    const reply = request.stage === 'assess'
      ? {passed:true, explanation:'Fixture passes.',issues:[]}
      : {answer:request.provider==='gemini'?'Cloud answer':request.prompt.includes('Who are you?')?'Follow-up answer':'First answer', handoff:'Fixture handoff'};
    return Promise.resolve(json({model:request.model, input_tokens:20, output_tokens:10,text:request.stage==='reply' ? reply.answer : JSON.stringify(reply)}));
  };
}
"""


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def verify(browser, base, width):
    page = browser.new_page(viewport={"width": width, "height": 860}, has_touch=width < 600,
                            is_mobile=width < 600, reduced_motion="reduce")
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    page.add_init_script("("+FIXTURE+")();")
    page.goto(base+"/workbench.html")
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
      installLocalTaskModels(['fixture:latest']);
      providerKeyStore.set('gemini','fixture-key');
      routingPool['ollama:fixture:latest']={enabled:true};
      selectedSlots.primary='ollama:fixture:latest';
      form.elements.policy.value='local';
      renderSlotControls();syncForm();
    }""")

    def send(message, previous_goal=None):
        page.locator("#goal").fill(message)
        page.locator("#run-button").click()
        page.wait_for_function("!busy && selectedRun?.status === 'completed'")
        if previous_goal:
            assert page.locator("#previous-turns").get_by_text(previous_goal,exact=True).is_visible()

    send("Hi")
    assert page.evaluate("calls[0].provider") == "ollama"
    assert page.locator("#previous-turns").is_hidden()
    send("Who are you?","Hi")
    assert page.locator("#previous-turns").get_by_text("First answer",exact=True).is_visible()
    assert page.locator("#trace").get_by_text("Follow-up answer",exact=True).is_visible()
    assert page.evaluate(r"""() => calls.slice(1).every(call => call.provider==='ollama' &&
      JSON.parse(call.prompt.split('\n')[1]).prior_turns[0].user==='Hi')""")
    assert page.evaluate("selectedRun.steps.every(step => !step.prompt?.includes('prior_turns'))")
    page.locator("#outline-open").click()
    search = page.locator("#chat-outline input")
    assert page.locator("#outline-results button").count() == 2
    search.fill("no such reply")
    assert page.locator("#outline-results button").count() == 0
    search.fill("FIRST answer")
    assert page.locator("#outline-results mark").inner_text() == "First answer"
    search.press("ArrowDown")
    page.keyboard.press("Enter")
    assert page.locator("#previous-turns .assistant-content").evaluate("e=>e===document.activeElement")
    page.wait_for_function("!document.querySelector('#outline-results').childElementCount")
    draft = page.locator("#goal")
    draft.fill("Keep this")
    page.locator("#previous-turns .assistant-content p").evaluate("""e=>{
        e.parentElement.focus();
        const range=document.createRange();
        range.setStart(e.firstChild,0); range.setEnd(e.firstChild,5);
        const selection=getSelection(); selection.removeAllRanges(); selection.addRange(range);
    }""")
    assert page.evaluate("getSelection().toString()") == "First"
    page.locator("#previous-turns .assistant-quote").click()
    assert draft.input_value() == "Keep this\n\n> First\n\n"
    draft.fill("")
    page.locator("#trace .assistant-quote").click()
    assert draft.input_value() == "> Follow-up answer\n\n"
    draft.fill("x"*4000)
    page.locator("#trace .assistant-quote").click()
    assert draft.input_value() == "x"*4000
    draft.fill("")
    assert page.evaluate("calls.length") == 3
    sent = page.evaluate("calls.length")

    page.evaluate("""() => {
      selectedSlots.primary='gemini:gemini-2.5-flash-lite';
      routingPool['ollama:fixture:latest']={enabled:false};
      routingPool['gemini:gemini-2.5-flash-lite']={enabled:true};
      renderSlotControls();syncForm();
    }""")
    send("A separate cloud request","Hi")
    assert page.evaluate("""since => calls.slice(since).every(call => call.provider==='gemini' &&
      !call.prompt.includes('prior_turns') && !call.prompt.includes('First answer'))""",sent)
    assert "Earlier turns were not sent" in page.locator("#chat-context-note").inner_text()

    page.locator("#new-chat" if width <= 760 else "#sidebar-new-chat").click()
    assert page.locator("#previous-turns").is_hidden()
    assert page.evaluate("document.activeElement.id") == "goal"
    sent = page.evaluate("calls.length")
    send("A fresh chat")
    assert page.evaluate("since => calls.slice(since).every(call => !call.prompt.includes('prior_turns'))",sent)
    page.evaluate("navigate('history')")
    page.locator('#history').get_by_role("button",name="Open trace").last.click()
    assert page.locator("#previous-turns").is_hidden()
    assert "Viewing a saved run" in page.locator("#chat-context-note").inner_text()
    sent = page.evaluate("calls.length")
    send("Fresh request after history")
    assert page.evaluate("since => calls.slice(since).every(call => !call.prompt.includes('prior_turns'))",sent)
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    page.close()
    print(f"PASS {width}px chat continuity, local/cloud isolation, new chat")


if __name__ == "__main__":
    assets=Path(__file__).resolve().parents[1]/"web"
    with ThreadingHTTPServer(("127.0.0.1", 0),partial(QuietHandler,directory=assets)) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        with sync_playwright() as playwright:
            b=playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            for w in (320,390,1440):
                verify(b,f"http://127.0.0.1:{server.server_port}",w)
            b.close()
        server.shutdown()
