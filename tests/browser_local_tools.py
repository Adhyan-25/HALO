"""Use real Workbench, Pi and CLI processes. Only model discovery and inference are simulated."""
import os
from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from playwright.sync_api import expect, sync_playwright

import app
import ram_engine
from browser_pi_document_endpoint import wait_for


class Engine:
    process = mapped = team = None
    disk = dict(id="local:ssd-example", name="Disk model", size=2_000_000_000, context=2048)

    def disk_options(self):
        return dict(state="off", ssd=True, files=[self.disk])

    def control(self, action, model=None, parallel=False):
        if action in ("start", "ssd"):
            self.process = Mock()
            self.process.poll.return_value = None
            if action == "ssd":
                assert model == self.disk["id"]
                self.mapped = self.disk
                self.loading = True
        if action == "stop":
            self.process = self.mapped = None
        return dict(state="running") if self.process else self.disk_options()

    def inventory(self):
        if self.mapped:
            rows = [] if self.loading else [dict(self.disk, provider="ssd")]
            self.loading = False
            return dict(data=rows, mapped=self.disk, scanning=not rows)
        return dict(data=[dict(id="local:ram", object="model", owned_by="folder", name="Memory model",
                               ram=3, vram=1, loaded=False)], available=8)


def inference(provider, model, prompt, limit, stage, strict_zero_cost, gguf_engine=None):
    assert gguf_engine is None
    assert strict_zero_cost and stage == "reply"
    assert (provider, model) in {("ssd", Engine.disk["id"]), ("magnitude", "local:ram")}
    answer = "Three words." if "Latest tool output:" in prompt else '{"tool":"run_cli","args":{"command":"wc -w","input":"a short note"}}'
    if "Update my project" in prompt:
        if "Latest tool output:" not in prompt:
            answer = '{"tool":"read_file","args":{"path":"note.txt"}}'
        elif '"edited":' in prompt:
            answer = '{"tool":"run_cli","args":{"command":"node --version"}}'
        elif '"exit":' in prompt:
            answer = "Finished the project task."
        else:
            answer = '{"tool":"edit_file","args":{"path":"note.txt","old_text":"red","new_text":"blue"}}'
    return dict(model=model, text=answer, input_tokens=100, output_tokens=15)


def verify(browser, origin, width, root, server):
    page = browser.new_page(viewport={"width":width, "height":820}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(origin + "/") else r.abort())
    page.goto(origin + "/workbench")
    local = page.locator("#local-open")
    picker = page.locator("#local-picker")
    goal = page.locator("#goal")
    expect(local).to_be_visible(timeout=15000)
    goal.fill("Count the words in a short note")
    local.click()
    picker.get_by_text("Run in RAM", exact=False).click()
    picker.get_by_text("Memory model", exact=False).click()
    expect(goal).to_be_focused()
    expect(goal).to_have_value("Count the words in a short note")
    for label in ("Memory model", "Disk model"):
        if label == "Disk model":
            local.click()
            picker.get_by_text("Switch to SSD", exact=False).click()
            picker.get_by_text("Disk model", exact=False).click()
            expect(picker.locator("#local-status")).to_contain_text("Loading")
            expect(picker.get_by_text("Choose another GGUF", exact=False)).to_have_count(0)
            expect(picker).to_be_hidden(timeout=12000)
            expect(goal).to_be_focused()
            goal.fill("Count three words again")
        expect(page.locator("#primary-label")).to_have_text(label)
        page.locator("#pi-toggle").click()
        expect(page.locator("#pi-toggle")).to_have_attribute("aria-pressed","true")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        if dest := os.getenv("HALO_QA_OUTPUT"):
            page.screenshot(path=str(Path(dest)/f"{width}-{label}.png"))
        page.locator("#run-button").click()
        wait_for(page, "!busy && selectedRun?.result === 'Three words.' && selectedRun.goal === " +
                 repr("/agent Count " + ("three words again" if label=="Disk model" else "the words in a short note")))
        expect(page.locator("#chat-context-note")).to_contain_text("wc -w")
        expect(page.locator("#pi-toggle")).to_have_attribute("aria-pressed","false")
    source = root / "note.txt"
    source.write_text("red")
    approved = []

    def review(folder, model, action, detail):
        approved.append(action)
        assert folder == root
        return width > 500 or action != "Run node --version"

    server.review_project = review
    before = page.evaluate("runs.length")
    page.locator("#composer-tools summary").click()
    page.locator("#choose-project").click()
    expect(page.locator("#project-name")).to_have_text(root.name)
    goal.fill("Update my project")
    page.locator("#run-button").click()
    expect(page.locator("#document-result")).to_contain_text("Edited note.txt", timeout=35000)
    if width < 500:
        expect(page.locator("#document-result")).to_contain_text("Denied")
    else:
        page.locator(".project-command summary").click()
        expect(page.locator(".project-command pre")).to_contain_text("v")
        expect(page.locator(".project-command summary")).to_contain_text("Exit 0")
    assert source.read_text() == "blue"
    assert approved == ["Read note.txt","Edit note.txt","Run node --version"], approved
    assert page.evaluate("runs.length") == before
    page.locator("#remove-project").click()
    expect(page.locator("#project-selection")).to_be_hidden()
    assert not errors, errors
    page.close()
    print("PASS", width, "RAM and SSD selection, Pi and CLI trace")


if __name__ == "__main__":
    config = dict(local_model="",local_models=[],local_model_versions={})
    with TemporaryDirectory() as tmp, patch.object(app,"DATA",Path(tmp)), patch.object(app,"settings",return_value=config), \
         patch.object(app,"discover_local_model"), patch.object(app.Handler,"log_message"), \
         patch.dict(os.environ,{"HALO_PI_DOCUMENT_PREVIEW":"1"}), patch("providers.relay_stage",inference), \
         patch.object(ram_engine,"engine",None), app.create_server(0) as server, sync_playwright() as pw:
        server.desktop = True
        server.pick_project = lambda: [tmp]
        Thread(target=server.serve_forever,daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
        try:
            for width in (390, 1366):
                server.engine = ram_engine.engine = Engine()
                verify(browser, f"http://127.0.0.1:{server.server_port}", width, Path(tmp), server)
        finally:
            browser.close()
            server.shutdown()
