"""Exercise shared Workbench skills with synthetic local and cloud relays."""
from functools import partial
import json
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from browser_public_release import PreviewServer
from browser_workbench_chat import FIXTURE, QuietHandler


NAME = "weekly-brief"
BODY = "Use a short heading and include fixture-marker-723."


def check(browser, origin, width):
    page = browser.new_page(viewport={"width": width, "height": 760}, is_mobile=width < 500,
                            has_touch=width < 500, reduced_motion="reduce")
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();" + """
      const relay = window.fetch;
      window.records = [];
      window.fetch = (url, options) => {
        if (url === '/api/record') records.push(JSON.parse(options.body));
        return relay(url,options);
      };
    """)
    page.goto(origin + "/workbench.html")
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
        providerKeyStore.set('openai', 'openai-fixture');
        routingPool['openai:gpt-4o-mini'] = {direct:true};
        renderSlotControls(); syncForm();
    }""")
    active = page.locator("#active-skills")
    enabled = page.locator("#skills-enabled")
    goal = page.locator("#goal")

    def choose(model):
        page.locator("#primary-trigger").press("Enter")
        page.locator(f'#model-results [data-model-id="{model}"]').press("Enter")
        expect(page.locator("#model-picker")).to_be_hidden()

    def send(message, provider, use_skill=True, private=False):
        before, saved = page.evaluate("[calls.length, records.length]")
        if message != goal.input_value():
            goal.fill(message)
        page.locator("#run-button").click()
        page.wait_for_function("n => !busy && calls.length > n && selectedRun?.status === 'completed'", arg=before)
        requests = page.evaluate("n => calls.slice(n)", before)
        assert len(requests) == 1 and requests[0]["provider"] == provider
        prompt = requests[0]["prompt"]
        assert prompt.count(BODY) == int(use_skill)
        if use_skill:
            payload = json.loads(prompt.split("\n", 1)[1])
            assert payload["request"] == message and payload["skills"] == [{"name": NAME, "body": BODY}]
        assert page.evaluate("selectedRun.goal") == message
        assert page.evaluate("records.length") == saved + int(not private)
        assert BODY not in page.evaluate("JSON.stringify([selectedRun,chatTurns,records,localStorage.getItem(HISTORY_STORAGE_KEY)])")

    choose("ollama:fixture:latest")
    goal.fill("Summarize the local report")
    page.locator("#composer-tools > summary").click()
    page.locator("#composer-skills").click()
    page.locator("#skills-file").set_input_files({
        "name": "SKILL.md", "mimeType": "text/markdown",
        "buffer": f"---\nname: {NAME}\ndescription: Weekly reports\nenabled: true\n---\n{BODY}\n".encode(),
    })
    expect(page.locator("#skills-body")).to_have_value(BODY)
    expect(page.locator("#skills-description")).to_have_text("Weekly reports")
    expect(enabled).to_be_disabled()
    page.locator("#skills-save").click()
    expect(enabled).not_to_be_checked()
    expect(enabled).to_be_in_viewport(ratio=1)
    expect(page.locator("#skills-sharing-note")).to_be_in_viewport(ratio=1)
    enabled.check()
    assert page.locator("#skill-library").evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    page.locator("#skills-close").click()
    expect(active).to_contain_text(NAME)
    expect(goal).to_have_value("Summarize the local report")
    assert page.evaluate("calls.length === 0 && document.documentElement.scrollWidth <= innerWidth + 1")
    send(goal.input_value(), "ollama")
    choose("openai:gpt-4o-mini")
    expect(active).to_contain_text("OpenAI")
    send("Summarize a public report", "openai")
    page.evaluate("""() => {
        providerKeyStore.remove('openai');
        providerKeyStore.set('anthropic', 'anthropic-fixture');
        routingPool['anthropic:claude-sonnet-4-6'] = {direct:true};
        renderSlotControls(); syncForm();
    }""")
    choose("anthropic:claude-sonnet-4-6")
    expect(active).to_contain_text("Anthropic")
    send("Summarize another report", "anthropic")
    assert page.evaluate("calls[2].api_key === 'anthropic-fixture' && !calls[2].prompt.includes('openai-fixture')")

    page.reload()
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    expect(active).to_contain_text(NAME)
    choose("ollama:fixture:latest")
    send("Summarize after reload", "ollama")
    page.locator("#composer-tools > summary").click()
    page.locator("#private-chat-toggle").click()
    expect(active).to_be_hidden()
    send("An incognito question", "ollama", use_skill=False, private=True)
    page.locator("#private-chat-exit").click()
    active.click()
    enabled.uncheck()
    page.locator("#skills-close").click()
    expect(active).to_be_hidden()
    send("Summarize without skills", "ollama", use_skill=False)
    page.locator("#composer-tools > summary").click()
    page.locator("#composer-skills").click()
    enabled.check()
    page.locator("#skills-delete").click()
    page.locator("#skills-delete").click()
    page.locator("#skills-close").click()
    expect(active).to_be_hidden()
    assert page.evaluate("localStorage.getItem('halo.skills.v1') === null")
    send("Summarize after removal", "ollama", use_skill=False)
    page.close()
    print(f"PASS {width}px shared skills, provider switches, reload, incognito, history and removal")


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with PreviewServer(("127.0.0.1", 0), partial(QuietHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as playwright:
            with playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
                for width in (320, 1440):
                    check(browser, f"http://127.0.0.1:{server.server_port}", width)
        server.shutdown()
