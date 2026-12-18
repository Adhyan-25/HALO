"""One chat submission uses the real Workbench router and a fake Windows desktop."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import Mock, patch

from playwright.sync_api import sync_playwright
from browser_workbench_chat_privacy import app, fake_relay, SETTINGS
from desktop_control import DesktopControl


def verify(browser, base, server):
    page = browser.new_page(viewport={"width": 1040, "height": 800})
    page.set_default_timeout(8000)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    page.on("pageerror", lambda error: print("PAGE ERROR", error))
    control = DesktopControl(Path("fixture"))
    control.native = Mock()
    control.start = Mock()
    control.finish = Mock(return_value="Tell me more")
    control.launcher = Mock()
    control.launcher.destination.side_effect = lambda value: value
    control.perform = Mock(return_value=(True,"Sent Windows actions."))
    server.halodive = control
    messages = []
    page.on("request", lambda req: messages.append((req.url,req.post_data)) if req.method=="POST" else None)
    for desktop in (False, True):
        server.desktop = desktop
        page.goto(base + "/workbench")
        page.wait_for_function("() => historyBackendReady && runtimeInfo.runtime === 'local'")
        tools = page.locator("#composer-tools summary")
        tools.click()
        item = page.locator("#halodive-open")
        if not desktop:
            assert item.is_hidden()
            continue
        item.click()
        page.locator("#halodive-voice").click()
        page.get_by_role("button",name="Done",exact=True).click()
        page.wait_for_function('() => document.querySelector("#goal").value === "Tell me more"')
        control.perform.assert_not_called()
        assert not any(url.endswith("/api/relay") for url,_ in messages)
        goal = page.locator("#goal")
        goal.fill("Open Chrome")
        page.locator("#run-button").click()
        page.wait_for_function("() => !busy && selectedRun?.result === 'Sent Windows actions.'")
        assert not any(url.endswith("/api/relay") for url,_ in messages)
        control.perform.assert_called_once_with([("open","chrome","")])
        goal.fill("Go to google dot com")
        page.locator("#run-button").click()
        page.wait_for_function("() => !busy && selectedRun?.goal === 'Go to google dot com'")
        control.perform.assert_called_with([("browse","chrome","https://google.com")])
        control.perform.reset_mock()
        assert not any(url.endswith("/api/relay") for url,_ in messages)
        page.evaluate("""() => {
          routingPool['ollama:fixture:latest'] = {enabled:true};
          selectedSlots.primary='ollama:fixture:latest';
          form.elements.policy.value='adaptive';
          renderSlotControls(); syncForm();
        }""")
        goal.fill("Write a greeting in Notepad")
        page.locator("#run-button").click()
        page.locator("#halodive-approve").wait_for()
        assert "Hello there" in page.locator("#halodive-plan").inner_text()
        assert control.perform.call_count == 0
        page.locator("#halodive-approve").click()
        page.wait_for_function("() => !busy && selectedRun?.goal === 'Write a greeting in Notepad'")
        assert control.perform.call_count == 1
        assert page.evaluate("selectedRun.steps[0].model_id === 'ollama:fixture:latest'")
        assert [json.loads(body)["stage"] for url,body in messages if url.endswith("/api/relay")] == ["solve"]
        goal.fill("Open Notepad then type a greeting")
        page.locator("#run-button").click()
        page.locator("#halodive-approve").wait_for()
        page.keyboard.press("Escape")
        page.wait_for_function("() => !busy")
        assert control.perform.call_count == 1
        goal.fill("How do I open Chrome?")
        page.locator("#run-button").click()
        page.wait_for_function("() => !busy && selectedRun?.goal === 'How do I open Chrome?'")
        assert control.perform.call_count == 1
        page.evaluate("""() => {
          providerKeyStore.set("openrouter", "fixture-only");
          routingPool["openrouter:openrouter/free"]={enabled:true,direct:true};
          composerPinnedId="openrouter:openrouter/free";
          renderSlotControls();syncForm();
        }""")
        goal.fill("Write a quick greeting in Notepad")
        page.locator("#run-button").click()
        page.wait_for_function("() => !busy || document.querySelector('#halodive-dialog').open")
        page.locator("#halodive-approve").wait_for()
        page.locator("#halodive-approve").click()
        page.wait_for_function("() => !busy")
        last = [json.loads(body) for url,body in messages if url.endswith("/api/relay")][-1]
        assert last["provider"] == "openrouter" and last["api_key"] == "fixture-only"
        assert all("fixture-only" not in body for url,body in messages if url.endswith("/api/halodive"))
        assert control.perform.call_count == 2
    print("PASS inline dictation, local open, Smart routing, cancel, normal chat, pinned provider, key isolation")
    page.close()


def relay(provider,model,prompt,*args,**kwargs):
    response = fake_relay(provider,model,prompt,*args,**kwargs)
    if "You plan Windows actions." in prompt:
        response["text"] = json.dumps({"answer":"open|notepad\ntype|notepad|Hello there","handoff":"windows"})
    return response


if __name__ == "__main__":
    with TemporaryDirectory() as directory, patch.object(app, "DATA", Path(directory)), \
        patch.object(app, "settings", return_value=SETTINGS), patch.object(app, "discover_local_model"), \
        patch.object(app, "server_providers", return_value={}), patch.object(app, "relay_stage", side_effect=relay), \
        patch.object(app.Handler, "log_message"), app.create_server(0) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
        try:
            verify(browser, f"http://127.0.0.1:{server.server_port}", server)
        finally:
            browser.close()
            server.shutdown()
