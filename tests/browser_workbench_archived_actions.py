"""Exercise saved-chat actions in a scrolled sidebar, without real data or providers."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import patch

from browser_workbench_chat_privacy import SETTINGS, app, db_rows, fake_relay, sync_playwright


def exercise(browser, base, width, started, release):
    grouped = "Archived grouped fixture"
    legacy = "Archived legacy fixture"
    renamed = "Renamed archived legacy"
    with app.database() as con:
        con.execute("DELETE FROM runs")
        for i, (rid, goal, cid) in enumerate([
            ("legacy", legacy, None), ("archived", grouped, "group-one"),
            *((f"filler-{i}", f"Filler {i}", f"group-{i}") for i in range(1, 30)),
        ]):
            payload = {"id": rid, "goal": goal, "result": "Fixture.", "status": "completed",
                       "created_at": (datetime(2026, 11, 1, 9, tzinfo=timezone.utc) + timedelta(days=i)).isoformat(), "conversation_id": cid}
            con.execute("INSERT INTO runs(payload) VALUES(?)", (json.dumps(payload),))
    snapshot = db_rows()
    page = browser.new_page(viewport={"width": width, "height": 650}, has_touch=width < 600)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    outgoing = []
    page.on("request", lambda req: outgoing.append(req.url) if req.method == "POST" else None)

    def open_drawer():
        if width < 760 and not page.locator("#workbench-menu").evaluate("(d) => d.open"):
            page.get_by_role("button", name="Open Workbench menu").click()

    def actions(name, keyboard=False):
        match = page.get_by_label("Chat actions: " + name, exact=True)
        match.scroll_into_view_if_needed()
        if keyboard:
            match.focus()
            page.keyboard.press("Enter")
        else:
            match.click()
        return match

    def clickable(button):
        button.wait_for(timeout=1500)
        page.wait_for_function("""b => {
          const r = b.getBoundingClientRect();
          const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return b === hit || b.contains(hit);
        }""", arg=button.element_handle(), timeout=1500)

    page.goto(base + "/workbench")
    page.wait_for_function("() => window.haloReady && historyBackendReady")
    open_drawer()
    summary = actions(legacy)
    delete = page.get_by_role("button", name="Delete run: " + legacy, exact=True)
    clickable(delete)
    page.keyboard.press("Escape")
    assert summary.evaluate("(s) => s === document.activeElement && !s.parentElement.open")
    actions(legacy, keyboard=True)
    rename = page.get_by_role("button", name="Rename chat: " + legacy, exact=True)
    rename.focus(timeout=2000)
    page.keyboard.press("Enter")
    page.get_by_label("Chat name").fill(renamed)
    page.get_by_role("button", name="Save", exact=True).click()
    assert page.get_by_label("Chat actions: " + renamed).is_visible()
    assert db_rows() == snapshot and not outgoing
    page.reload()
    page.wait_for_function("() => window.haloReady && historyBackendReady")
    open_drawer()
    assert page.get_by_label("Chat actions: " + renamed).count() == 1
    if width < 760:
        page.get_by_role("button", name="Close Workbench menu").click()
    page.evaluate("""() => {
      routingPool['ollama:fixture:latest'] = {enabled:true};
      selectedSlots.primary = 'ollama:fixture:latest';
      form.elements.policy.value = 'local';
      renderSlotControls();syncForm();
    }""")
    page.locator("#goal").fill("Active fixture while editing history")
    page.get_by_role("button", name="Send request", exact=True).click()
    assert started.wait(5)
    open_drawer()
    actions(grouped)
    delete_group = page.get_by_role("button", name="Delete chat: " + grouped, exact=True)
    assert delete_group.is_enabled()
    clickable(delete_group)
    delete_group.click()
    dialog = page.get_by_role("dialog", name="Delete this chat?")
    dialog.get_by_role("button", name="Cancel").click()
    assert db_rows() == snapshot
    actions(renamed)
    delete = page.get_by_role("button", name="Delete run: " + renamed, exact=True)
    clickable(delete)
    delete.click()
    dialog = page.get_by_role("dialog", name="Delete this run?")
    dialog.get_by_role("button", name="Delete", exact=True).click()
    dialog.wait_for(state="hidden")
    assert [r["id"] for r in db_rows()] == [r["id"] for r in snapshot if r["id"] != "legacy"]
    assert page.evaluate("busy")
    release.set()
    page.wait_for_function("() => !busy && activeChatResult?.status === 'completed'")
    assert db_rows()[-1]["goal"] == "Active fixture while editing history"
    if width < 760:
        page.get_by_role("button", name="Close Workbench menu").click()
    started.clear()
    release.clear()
    active = "Active fixture while editing history"
    page.locator("#goal").fill("Follow up in the active fixture")
    page.get_by_role("button", name="Send request", exact=True).click()
    assert started.wait(5)
    open_drawer()
    actions(active)
    active_delete = page.get_by_role("button", name="Delete chat: " + active, exact=True)
    assert active_delete.is_disabled()
    assert page.get_by_text("Wait until this chat finishes working.", exact=True).is_visible()
    release.set()
    page.wait_for_function("() => !busy && activeChatResult?.status === 'completed'")
    assert db_rows()[-1]["goal"] == "Follow up in the active fixture"
    # Idle grouped deletion still scopes to the selected archived chat.
    actions(grouped)
    clickable(delete_group)
    delete_group.click()
    page.get_by_role("dialog", name="Delete this chat?").get_by_role("button", name="Delete", exact=True).click()
    page.get_by_role("dialog", name="Delete this chat?").wait_for(state="hidden")
    assert [r["id"] for r in db_rows()[0:-2]] == [r["id"] for r in snapshot if r["id"] not in {"legacy", "archived"}]
    page.close()
    print(f"PASS {width}px: visible lower-row actions, keyboard and pointer, legacy rename/reload, exact archived delete while another chat runs")


if __name__ == "__main__":
    for width in (320, 1440):
        started, release = Event(), Event()
        def staged(*args, **kwargs):
            started.set()
            release.wait(30)
            return fake_relay(*args, **kwargs)
        with TemporaryDirectory(prefix="halo-archived-fixture-") as directory, \
                patch.object(app, "DATA", Path(directory)), patch.object(app, "discover_local_model"), \
                patch.object(app, "settings", return_value=SETTINGS), patch.object(app, "server_providers", return_value={}), \
                patch.object(app, "relay_stage", side_effect=staged), patch.object(app.Handler, "log_message"), \
                app.create_server(0) as server, sync_playwright() as pw:
            Thread(target=server.serve_forever, daemon=True).start()
            browser = pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            try:
                exercise(browser, f"http://127.0.0.1:{server.server_port}", width, started, release)
            finally:
                release.set()
                browser.close()
                server.shutdown()
