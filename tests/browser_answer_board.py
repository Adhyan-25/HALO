"""Exercise the board offline with synthetic runs. No external models or credentials."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright, expect
from browser_workbench_chat import FIXTURE, QuietHandler


def verify(browser, base):
    page = browser.new_page(viewport={"width":1280,"height":820}, reduced_motion="reduce")
    page.set_default_timeout(7000)
    errors = []
    page.on("pageerror",lambda error: errors.append(str(error)))
    page.add_init_script("("+FIXTURE+")();")
    page.goto(base+"/workbench.html")
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
      const goal = "How should we test a new checkout flow?";
      const samples = ["**Start with the happy path**. Verify checkout and refund.", "Check the receipt. Verify stock changes.", "Map invalid payments."];
      mergeRuns(samples.map((result,i)=>({id:String(i),goal,result,policy:"local",conversation_id:"c"+i,
        status:i===2?"partial":"completed",metrics:{latency_ms:1200+i*200,cloud_cost_usd:0},
        steps:[{model:"Provider "+i,status:"ok",stage:"reply"}]})));
      saveChatProjects([{id:"demo",name:"Checkout",chats:["chat:c0","chat:c1"]}]);
    }""")
    p = page.locator
    p("#board-open").click()
    p("#board-project").select_option("demo")
    expect(p(".board-result")).to_have_count(2)
    p(".board-result").first.click()
    p("#board-add").click()
    p("#board-search").fill("receipt")
    p(".board-result").click()
    expect(p(".board-card")).to_have_count(2)
    p("#board-check").click()
    p("#board-value").fill("REFUND")
    p("#board-value").press("Enter")
    expect(p(".board-score").first).to_contain_text("1/1")
    expect(p(".board-score").last).to_contain_text("0/1")
    p("#board-remember").click()
    page.get_by_text("Choose",exact=True).first.click()
    expect(p(".board-diff").last).to_have_text("0 gained · 1 lost")
    if os.getenv("BOARD_SCREEN"):
        p("#answer-board").screenshot(path=os.environ["BOARD_SCREEN"])
    p("#board-blind").click()
    expect(p("#board-cards")).not_to_contain_text("Provider")
    page.get_by_text("Choose",exact=True).first.click()
    text = p(".board-chosen .board-answer").inner_text()
    p("#board-blind").click()
    expect(p(".board-chosen .board-answer")).to_have_text(text)
    expect(p("#board-cards")).to_contain_text("Provider")
    p(".board-chosen").get_by_text("Add to draft").click()
    assert p("#board-text").input_value()
    p("#board-insert").click()
    assert p("#goal").input_value()
    assert page.evaluate("calls.length===0")
    page.reload()
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    p("#board-open").click()
    expect(p(".board-card")).to_have_count(2)
    expect(p(".board-chosen .board-answer")).to_have_text(text)
    p("#board-check").click()
    p("#board-restore").click()
    expect(p(".board-score").first).to_contain_text("1/1")
    p("#board-forget").click()
    assert page.evaluate("!localStorage.getItem('halo.answer-checks.v1')")
    page.set_viewport_size({"width":375,"height":740})
    assert p("#answer-board").evaluate("el=>el.scrollWidth <= el.clientWidth+1")
    assert p("#board-cards").evaluate("el=>el.scrollWidth>el.clientWidth")
    p("#board-close").click()
    page.set_viewport_size({"width":1280,"height":820})
    page.evaluate("""() => {comparison=runs.slice(0,2);renderComparison();navigate('compare')}""")
    page.get_by_text("Blind review answers",exact=True).click()
    expect(p("#board-blind")).to_have_text("Reveal models")
    p("#board-blind").click()
    p("#board-cards").get_by_text("Fix gaps",exact=True).click()
    assert "Includes · REFUND" in p("#goal").input_value()
    assert page.evaluate("calls.length===0")
    page.evaluate("forgetAllHistoryView()")
    assert page.evaluate("!localStorage.getItem('halo.answer-board.v1')")
    assert not errors,errors
    page.close()
    print("PASS project filters, checks, blind review, draft, persistence, mobile and history clearing")


if __name__ == "__main__":
    assets = Path(__file__).resolve().parents[1]/"web"
    with ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=assets)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
                verify(browser,f"http://127.0.0.1:{server.server_port}")
        finally:
            server.shutdown()
