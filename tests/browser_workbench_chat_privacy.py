"""Exercise HALO chat controls against its actual loopback SQLite server.

Ollama inference and its inventory are fixtures; no credentials, real models,
or external network requests are used.
"""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from urllib import request, error

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
from playwright.sync_api import sync_playwright

MODEL = "fixture:latest"
DIGEST = "sha256:" + "a" * 64
SETTINGS = {"local_model": MODEL, "local_models": [MODEL], "local_model_versions": {MODEL: DIGEST}}
PRIVATE_TOKEN = "private-fixture-83bf"


def fake_relay(provider, model, prompt, max_tokens, stage, key, strict, **kwargs):
    if stage == "assess":
        body = {"passed": True, "explanation": "Fixture pass.", "issues": []}
    else:
        body = {"answer": "Fixture reply.", "handoff": "Fixture."}
    return {"model": model, "text": json.dumps(body), "input_tokens": 12, "output_tokens": 8,
            "model_version": DIGEST, "verified_inference_ms": 9}


def db_rows():
    with app.database() as con:
        return [json.loads(p[0]) for p in con.execute("SELECT payload FROM runs ORDER BY seq")]


def test_page(browser, base, width):
    page = browser.new_page(viewport={"width": width, "height": 850}, has_touch=width < 600)
    page.route("**/*", lambda route: route.continue_()
               if route.request.url.startswith(base + "/") else route.abort())
    outbound = []
    page.on("request", lambda req: outbound.append((req.url, req.post_data)) if req.method == "POST" else None)
    page.goto(base + "/workbench")
    page.wait_for_function("() => typeof historyBackendReady !== 'undefined' && historyBackendReady && runtimeInfo.runtime === 'local'")
    def configure():
        page.evaluate("""() => {
          routingPool['ollama:fixture:latest'] = {enabled:true};
          selectedSlots.primary = 'ollama:fixture:latest';
          form.elements.policy.value = 'local';
          routingPrefs.save({...routingPrefs.get(), learn:true});
          renderSlotControls();syncForm();
        }""")
    configure()

    def send(text=None, edit=False):
        if text is not None:
            page.locator("#goal").fill(text)
        last = page.evaluate("selectedRun?.id")
        page.get_by_role("button", name="Send edited prompt" if edit else "Send request", exact=True).click()
        page.wait_for_function("last => !busy && selectedRun?.id !== last && selectedRun?.status === 'completed'", arg=last)

    # Schedules are local reminders. Advance a synthetic job by changing its stored deadline.
    def schedules():
        page.locator("#composer-tools > summary").click()
        page.locator("#schedule-open").click()

    def make_due():
        page.evaluate("""() => {
            const key = 'halo.schedules.v1', jobs = JSON.parse(localStorage.getItem(key));
            jobs[0].at = Date.now() - 10 * 86400000;
            localStorage.setItem(key,JSON.stringify(jobs));
            refreshScheduleCount();
        }""")

    assert page.evaluate("scheduleTimer === undefined")
    # A deadline updates the open list and composer without user interaction.
    page.evaluate("""() => {
        localStorage.setItem(SCHEDULE_KEY, JSON.stringify([{text:"Timer fixture",days:0,at:Date.now()+1500}]));
        refreshScheduleCount();
    }""")
    assert page.evaluate("scheduleTimer !== undefined")
    schedules()
    page.locator("#schedule-list .due").wait_for(timeout=5000)
    assert page.locator("#schedule-due").text_content() == "1 prompt due"
    assert page.evaluate("scheduleTimer === undefined")
    page.locator("#schedule-list").get_by_text("Done").click()
    page.locator("#schedule-close").click()
    before_schedule = len(outbound)
    page.locator("#goal").fill("Schedule fixture")
    schedules()
    page.locator("#schedule-copy").click()
    page.locator("#schedule-save").click()
    page.locator("#schedule-close").click()
    make_due()
    page.locator("#schedule-due").click()
    page.locator("#schedule-list").get_by_text("Done").click()
    assert page.evaluate("localStorage.getItem('halo.schedules.v1')") is None
    page.locator("#schedule-copy").click()
    page.locator("#schedule-repeat").select_option("7")
    page.locator("#schedule-save").click()
    assert page.locator("#schedule-list p").inner_text() == "Schedule fixture"
    assert page.locator("#schedule-library").evaluate("el => el.scrollWidth <= el.clientWidth")
    page.locator("#schedule-close").click()
    assert page.locator("#schedule-due").is_hidden()
    make_due()
    page.locator("#goal").fill("x"*4000)
    page.locator("#schedule-due").click()
    page.locator("#schedule-list").get_by_text("Add to draft").click()
    assert page.locator("#goal").input_value() == "x"*4000
    assert "Nothing was added" in page.locator("#schedule-status").inner_text()
    page.locator("#schedule-close").click()
    page.locator("#goal").fill("Context")
    page.locator("#schedule-due").click()
    page.locator("#schedule-list").get_by_text("Add to draft").click()
    assert page.locator("#goal").input_value() == "Context\n\nSchedule fixture"
    page.locator("#schedule-due").click()
    page.locator("#schedule-list").get_by_text("Done").click()
    assert page.evaluate("Math.round((JSON.parse(localStorage.getItem('halo.schedules.v1'))[0].at-Date.now())/86400000)") == 4
    page.locator("#schedule-close").click()
    make_due()
    assert len(outbound) == before_schedule
    send("First fixture question")
    before_memory = len(outbound)
    page.locator("#trace .assistant-remember").click()
    memory = page.locator("#memory-body")
    assert memory.input_value() == "Fixture reply."
    assert page.evaluate("localStorage.getItem('halo.memories.v1')") is None
    memory.fill("Synthetic preference 384")
    page.locator("#memory-save").click()
    assert page.locator("#memory-library").evaluate("el => el.scrollWidth <= el.clientWidth")
    page.locator("#memory-close").click()
    assert len(outbound) == before_memory
    send("Second fixture question")
    assert all("Synthetic preference" not in (data or "") for _, data in outbound)
    original = db_rows()
    assert len(original) == 2 and original[-1]["conversation_id"] == original[0]["conversation_id"]
    page.locator("#goal").fill("unsent draft")
    page.locator("#previous-turns").get_by_role("button", name="Edit prompt", exact=True).click()
    assert page.locator("#goal").input_value() == "First fixture question"
    assert db_rows() == original
    page.get_by_role("button", name="Cancel edit").click()
    assert page.locator("#goal").input_value() == "unsent draft"
    page.locator("#conversation-prompt").get_by_role("button", name="Edit prompt", exact=True).click()
    page.locator("#goal").fill("Second edited fixture question")
    send(edit=True)
    after_edit = db_rows()
    assert after_edit[:2] == original
    assert after_edit[2]["conversation_id"] != original[0]["conversation_id"]
    assert "chat_prefix_ids" not in after_edit[2] and "conversation_title" not in after_edit[2]
    assert page.evaluate("runs[0].chat_prefix_ids") == [original[0]["id"]]
    relay_inputs = [json.loads(data) for url, data in outbound if url.endswith("/api/relay") and data]
    assert any("First fixture question" in body["prompt"] and "Second edited fixture question" in body["prompt"] for body in relay_inputs)
    assert not any("Second fixture question" in body["prompt"] and "Second edited fixture question" in body["prompt"] for body in relay_inputs)

    if width < 760:
        page.get_by_role("button", name="Open Workbench menu").click()
    summary = page.locator('summary[aria-label="Chat actions: First fixture question"]')
    summary.focus()
    page.keyboard.press("Enter")
    page.get_by_role("button", name="Pin chat: First fixture question").click()
    assert page.locator("#chat-list").get_by_role("heading", name="Pinned").is_visible()
    assert page.locator("#chat-list .saved-chat-row").first.inner_text().startswith("First fixture question")
    assert db_rows() == after_edit
    page.reload()
    page.wait_for_function("() => typeof historyBackendReady !== 'undefined' && historyBackendReady")
    configure()
    if width < 760:
        page.get_by_role("button", name="Open Workbench menu").click()
    assert page.locator("#chat-list .saved-chat-row").first.inner_text().startswith("First fixture question")
    summary.click()
    page.get_by_role("button", name="Unpin chat: First fixture question").click()
    assert page.locator("#chat-list .saved-chat-row").first.inner_text().startswith("Second edited fixture question")
    summary.click()
    page.get_by_role("button", name="Pin chat: First fixture question").click()
    summary.click()
    delete = page.get_by_role("button", name="Delete chat: First fixture question")
    delete.click()
    dialog = page.get_by_role("dialog", name="Delete this chat?")
    dialog.get_by_role("button", name="Cancel").click()
    assert db_rows() == after_edit
    summary.click()
    delete.click()
    dialog.get_by_role("button", name="Delete", exact=True).click()
    dialog.wait_for(state="hidden")
    assert db_rows() == after_edit[2:]
    assert page.evaluate("JSON.parse(localStorage.getItem(CHAT_PINS_KEY)).length") == 0
    assert page.evaluate("runs.every(run => run.goal !== 'First fixture question')")
    if width < 760:
        page.get_by_role("button", name="Close Workbench menu").click()

    page.locator("#composer-tools > summary").click()
    page.locator("#memory-open").click()
    assert memory.input_value() == "Synthetic preference 384"
    memory.fill("Revised preference")
    page.locator("#memory-save").click()
    page.locator("#memory-close").click()
    page.locator("#goal").fill("Draft")
    page.keyboard.press("Control+k")
    page.locator("#jump input").fill("saved memories")
    page.locator("#jump-results button").click()
    page.locator("#memory-insert").click()
    assert page.locator("#goal").input_value() == "Draft\n\nContext:\nRevised preference"
    page.locator("#goal").fill("")
    page.locator("#composer-tools > summary").click()
    page.get_by_role("button", name="Incognito", exact=True).click()
    assert page.locator("#private-chat-note").is_visible()
    assert "Cloud models still receive" in page.locator("#private-chat-note").inner_text()
    db_before = db_rows()
    persistent_state = page.evaluate("""() => ({
        local: JSON.stringify(localStorage), session: JSON.stringify(sessionStorage),
        observations: JSON.stringify(routingPrefs.samples()),
        evidence: JSON.stringify([...workbenchContractEvidence.entries()]),
    })""")
    assert page.locator("#schedule-open").evaluate("el=>el.hidden")
    assert page.locator("#schedule-due").is_hidden()
    assert page.locator("#schedule-list").inner_text() == ""
    assert all("Schedule fixture" not in (data or "") for _, data in outbound)
    assert page.locator("#memory-open").evaluate("el=>el.hidden")
    assert page.locator("#skills-open").evaluate("el=>el.hidden")
    page.keyboard.press("Control+k")
    page.locator("#jump input").fill("my skills")
    assert page.locator("#jump-results button").count() == 0
    page.locator('#jump .close-button').click()
    out_before = len(outbound)
    send("First " + PRIVATE_TOKEN)
    send("Second " + PRIVATE_TOKEN)
    assert page.locator(".assistant-remember").count() == 0
    assert page.evaluate("activeChatId === null && activeChatTitle === ''")
    assert page.locator("#previous-turns").get_by_text("First " + PRIVATE_TOKEN).is_visible()
    assert db_rows() == db_before
    private_requests = outbound[out_before:]
    assert private_requests and all(url.endswith("/api/relay") for url, _ in private_requests)
    assert any(PRIVATE_TOKEN in (data or "") for _, data in private_requests)
    assert page.evaluate("""() => ({
        local: JSON.stringify(localStorage), session: JSON.stringify(sessionStorage),
        observations: JSON.stringify(routingPrefs.samples()),
        evidence: JSON.stringify([...workbenchContractEvidence.entries()]),
    })""") == persistent_state
    page.locator("#private-chat-exit").click()
    page.locator("#schedule-due").click()
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#schedule-list").get_by_text("Delete").click()
    assert page.evaluate("localStorage.getItem('halo.schedules.v1')") is None
    page.locator("#schedule-close").click()
    assert page.locator("#private-chat-note").is_hidden()
    assert not page.get_by_text("Second " + PRIVATE_TOKEN, exact=True).count()
    page.locator("#composer-tools > summary").click()
    page.get_by_role("button", name="Incognito", exact=True).click()
    send("Third " + PRIVATE_TOKEN)
    page.locator("#goal").fill("Unsent " + PRIVATE_TOKEN)
    page.reload()
    page.wait_for_function("() => typeof historyBackendReady !== 'undefined' && historyBackendReady")
    assert page.locator("#private-chat-note").is_hidden()
    assert page.locator("#goal").input_value() == ""
    page.locator("#composer-tools > summary").click()
    page.locator("#memory-open").click()
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#memory-delete").click()
    assert page.evaluate("localStorage.getItem('halo.memories.v1')") is None
    page.locator("#memory-close").click()
    assert page.evaluate("(token) => !JSON.stringify(runs).includes(token)", PRIVATE_TOKEN)
    assert db_rows() == db_before
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    page.close()
    print(f"PASS {width}px: edit branch, exact deletion, incognito storage and SQLite unchanged")


def test_endpoint(base):
    def delete(data, origin=None):
        headers = {"Content-Type": "application/json"}
        if origin:
            headers["Origin"] = origin
        try:
            res = request.urlopen(request.Request(base + "/api/history/delete",
                                  data=json.dumps(data).encode(), headers=headers))
            return res.status
        except error.HTTPError as exc:
            return exc.code
    with app.database() as con:
        con.execute("DELETE FROM runs")
        for rid, cid in (("legacy", None), ("first", "target"), ("older", "target"),
                         ("unrelated", "untouched"), ("other", None)):
            con.execute("INSERT INTO runs(payload) VALUES (?)", (json.dumps({"id": rid, "conversation_id": cid}),))
    message = {"conversation_id": "target", "run_ids": ["first", "legacy", "unrelated"]}
    assert delete(message) == 403
    assert delete(message, "https://example.test") == 403
    assert delete({"conversation_id": "", "run_ids": []}, base) == 400
    assert delete(message, base) == 200
    assert [row["id"] for row in db_rows()] == ["unrelated", "other"]
    print("PASS local delete requires same origin; removes matching archived and legacy rows only")


if __name__ == "__main__":
    for w in (320, 1440):
        with TemporaryDirectory(prefix="halo-chat-fixture-") as directory, \
                patch.object(app, "DATA", Path(directory)), patch.object(app, "discover_local_model"), \
                patch.object(app, "settings", return_value=SETTINGS), patch.object(app, "server_providers", return_value={}), \
                patch.object(app, "relay_stage", side_effect=fake_relay), patch.object(app.Handler, "log_message"):
            with app.create_server(0) as server, sync_playwright() as playwright:
                Thread(target=server.serve_forever, daemon=True).start()
                base = f"http://127.0.0.1:{server.server_port}"
                browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
                try:
                    test_page(browser, base, w)
                    test_endpoint(base)
                finally:
                    browser.close()
                    server.shutdown()
