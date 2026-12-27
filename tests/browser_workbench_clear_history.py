"""Explicit desktop/browser history deletion with isolated storage and no real models."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from urllib import request, error

from browser_workbench_chat_privacy import SETTINGS, app, db_rows, sync_playwright


def seed():
    with app.database() as con:
        con.execute("DELETE FROM runs")
        for i in range(55):
            row = {"id": f"run-{i}", "conversation_id": f"chat-{i}", "goal": f"Fixture chat {i}",
                   "result": "Fixture answer", "status": "completed", "created_at": "2026-12-04T00:00:00Z"}
            con.execute("INSERT INTO runs(payload) VALUES (?)", (json.dumps(row),))


def verify_endpoint(base):
    seed()
    expected = { "confirmation": "delete-all-history" }

    def send(body, origin=base, fetch_site="same-origin"):
        headers = {"Content-Type": "application/json", "Sec-Fetch-Site": fetch_site}
        if origin:
            headers["Origin"] = origin
        req = request.Request(base + "/api/history/clear", data=json.dumps(body).encode(), headers=headers)
        try:
            with request.urlopen(req) as res:
                return res.status, json.load(res)
        except error.HTTPError as exc:
            return exc.status, json.load(exc)

    assert send({}, None)[0] == 403
    assert send(expected, "https://outside.example")[0] == 403
    assert send(expected, base, "cross-site")[0] == 403
    assert send({})[0] == 400
    with app.RUN_LOCK:
        assert send(expected)[0] == 409
    assert len(db_rows()) == 55
    with patch.object(app, "database", side_effect=app.sqlite3.OperationalError("fixture failure")):
        assert send(expected)[0] == 500
    assert len(db_rows()) == 55
    assert send(expected) == (200, {"ok": True})
    assert not db_rows()
    print("PASS backend: exact same-origin confirmation, busy/SQLite failure guards, deletes all 55 rows")


def verify(browser, base, width, hosted=False):
    seed()
    context = browser.new_context(viewport={"width": width, "height": 850}, has_touch=width < 600)
    page = context.new_page()
    clear_requests = []
    fail = [not hosted]

    def route(route):
        req = route.request
        if not req.url.startswith(base + "/"):
            return route.abort()
        if hosted and req.url.endswith("/api/state"):
            return route.fulfill(status=404, json={})
        if hosted and req.url.endswith("/api/relay"):
            return route.fulfill(json={"runtime": "hosted", "desktop": False, "local_models": []})
        if req.url.endswith("/api/history/clear"):
            clear_requests.append(req.post_data_json)
            if fail[0]:
                return route.fulfill(status=500, json={"error": "Could not delete local history."})
        return route.continue_()

    context.route("**/*", route)
    page.set_default_timeout(4500)
    page.goto(base + "/workbench")
    page.wait_for_function("() => historyBackendReady")
    page.evaluate("""() => {
      if (!runs.length) mergeRuns([{id:'browser-fixture', conversation_id:'web-existing', goal:'Browser saved history',
        result:'Fixture answer', status:'completed', created_at:'2026-12-01T00:00:00Z'}]);
      const id = runs[0].conversation_id;
      writeChatPins(new Set(["chat:" + id]));
      localStorage.setItem('halo-fixture-unrelated-setting', 'unchanged');
      sessionStorage.setItem('halo-fixture-live-key', 'synthetic-only');
    }""")
    before = page.evaluate("Object.fromEntries(Object.entries(localStorage))")
    before_session = page.evaluate("Object.fromEntries(Object.entries(sessionStorage))")
    other_tab = context.new_page()
    other_tab.goto(base + "/workbench")
    other_tab.wait_for_function("() => historyBackendReady && runs.length > 0")
    page.goto(base + "/workbench")
    page.wait_for_function("() => historyBackendReady")
    # Exercise Cancel while there is still saved history to delete.
    page.evaluate("() => navigate('history')")
    page.locator("#clear-history").click()
    page.get_by_role("dialog", name="Delete all history?").get_by_role("button", name="Cancel").click()
    assert page.url.endswith("#history") and page.evaluate("runs.length > 0")
    page.evaluate("() => navigate('workbench')")
    stale_state = []
    if not hosted:
        stale = context.new_page()
        stale.route("**/api/state", lambda delayed: stale_state.append(delayed))
        stale.goto(base + "/workbench", wait_until="domcontentloaded")
        stale.locator("#sidebar-new-chat").wait_for(state="attached")
    if width < 760:
        page.get_by_role("button", name="Open Workbench menu").click()
    page.get_by_role("button", name="Settings", exact=True).click()
    settings = page.get_by_role("dialog", name="Settings")
    settings.get_by_text("Advanced settings", exact=True).click()
    control = settings.get_by_role("button", name="Delete all history", exact=True)
    control.click()
    confirmation = page.get_by_role("dialog", name="Delete all history?")
    assert ("browser profile" if hosted else "HALO Desktop on this computer") in confirmation.inner_text()
    assert "provider keys" in confirmation.inner_text()
    assert confirmation.get_by_role("button", name="Cancel").evaluate("b => b === document.activeElement")
    page.keyboard.press("Escape")
    assert not confirmation.is_visible() and settings.is_visible()
    assert len(db_rows()) == 55 and not clear_requests
    assert control.evaluate("b => b === document.activeElement")
    await_history = page.evaluate("runs.length")
    assert await_history
    page.evaluate("() => { busy = true; updateHistoryDeletionControls(); }")
    assert control.is_disabled()
    assert settings.get_by_text("Wait until the current task finishes before deleting history.", exact=True).is_visible()
    page.evaluate("() => { busy = false; updateHistoryDeletionControls(); }")
    assert page.evaluate("runs.length") == await_history
    control.click()
    if not hosted:
        confirmation.get_by_role("button", name="Delete all history", exact=True).click()
        confirmation.get_by_role("status").get_by_text("Could not delete local history.").wait_for()
        assert page.evaluate("runs.length") > 0 and len(db_rows()) == 55
        fail[0] = False
    confirmation.get_by_role("button", name="Delete all history", exact=True).click()
    confirmation.wait_for(state="hidden")
    assert settings.is_visible()
    assert page.evaluate("runs.length === 0 && pinnedChatKeys.size === 0")
    other_tab.wait_for_function("() => runs.length === 0 && pinnedChatKeys.size === 0")
    if not hosted:
        assert len(stale_state) == 1
        stale_state[0].fulfill(json={"settings": {}, "runs": [{
            "id": "delayed-run", "conversation_id": "delayed-chat", "goal": "Stale pre-clear fixture",
            "result": "Fixture answer", "status": "completed", "created_at": "2026-12-01T00:00:00Z",
        }]})
        stale.wait_for_function("() => historyBackendReady && runs.length === 0")
        assert stale.evaluate("localStorage.getItem(HISTORY_STORAGE_KEY) === null")
    assert len(db_rows()) == (55 if hosted else 0)
    assert clear_requests == ([] if hosted else [{"confirmation": "delete-all-history"}] * 2)
    after = page.evaluate("Object.fromEntries(Object.entries(localStorage))")
    assert after.get("halo-fixture-unrelated-setting") == before["halo-fixture-unrelated-setting"]
    assert before_session.get("halo-fixture-live-key") == page.evaluate("sessionStorage.getItem('halo-fixture-live-key')")
    page.reload()
    page.wait_for_function("() => historyBackendReady")
    assert page.evaluate("runs.length === 0")
    page.evaluate("() => navigate('history')")
    assert page.locator("#clear-history").is_hidden()
    assert page.locator("#history-chat").is_visible()
    context.close()
    print(f"PASS {width}px hosted={hosted}: settings shortcut, default Cancel/Escape, "
          "no clearing before confirmation, storage and SQLite scope, no history returns on reload")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="halo-delete-history-fixture-") as directory, \
         patch.object(app, "DATA", Path(directory)), patch.object(app, "discover_local_model"), \
         patch.object(app, "settings", return_value=SETTINGS), patch.object(app, "server_providers", return_value={}), \
         patch.object(app.Handler, "log_message"), app.create_server(0) as server, sync_playwright() as pw:
        server.desktop = True
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        if os.getenv("HALO_CLEAR_RUN_ENDPOINT_ONLY"):
            verify_endpoint(base)
        else:
            with pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
                verify(browser, base, 390)
                verify(browser, base, 1440, hosted=True)
            verify_endpoint(base)
        server.shutdown()
