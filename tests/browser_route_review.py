"""Exercise matched route review and feedback offline with synthetic runs. No external models or credentials."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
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
      const sample = (id,policy,stage,goal="Private test question") => ({
        id,policy,workflow:"general",mode:"live",status:"completed",goal,result:"Sensitive answer "+id,
        metrics:{first_text_ms:350,cloud_calls:2,latency_ms:1200,cloud_tokens:45,cloud_cost_usd:0.01},
        steps:[{stage,model:"Private model "+id,status:"ok",route:{transition:"retry"},prompt:"secret prompt"}]
      });
      const direct=sample("direct","local","reply"),smart=sample("smart","adaptive","solve");
      smart.metrics.latency_ms=2400;
      const failed={...smart,id:"failed",status:"failed",result:""};
      const other=sample("different","local","reply","Different question");
      mergeRuns([direct,other,failed,smart]);
      renderTrace(direct);
      comparison=[direct,smart,failed];
      renderComparison();
    }""")
    p=page.locator
    assert not p("#board-open,.assistant-board").count()
    p("#trace .run-explanation > summary").click()
    p("#trace").get_by_text("Compare answers blind").click()
    expect(p(".review-answers article")).to_have_count(2)
    expect(p(".review-answers")).not_to_contain_text("Private model")
    assert "different" not in p(".review-answers").inner_text()
    page.get_by_text("Prefer this answer",exact=True).first.click()
    chosen = p(".review-answers .assistant-content").first.inner_text()
    page.get_by_text("Reveal routes",exact=True).click()
    expect(p(".review-answers .assistant-content").first).to_have_text(chosen)
    expect(p(".review-answers")).to_contain_text("Private model")
    expect(p(".route-review .field-note")).to_contain_text("Your choice")
    expect(p(".review-answers")).to_contain_text("to first text")
    expect(p(".review-answers")).to_contain_text("2 cloud calls")
    expect(p(".review-answers")).to_contain_text("Smart")
    expect(p(".review-answers")).to_contain_text("Direct")
    p(".route-review .review-feedback > summary").click()
    panel=p(".route-review .review-feedback")
    assert panel.locator("button").is_disabled()
    for field in ["Route","My choice","Estimated cost","Retries"]:
        panel.get_by_label(field,exact=True).check()
    panel.get_by_label("Estimated cost",exact=True).uncheck()
    panel.get_by_label("Did the routing details change your choice?").select_option(label="No")
    panel.locator(".setup-review summary").click()
    panel.get_by_label("What was hardest?").select_option(label="API key")
    assert json.loads(panel.locator("pre").inner_text())["blocker"]=="API key"
    panel.get_by_label("What was hardest?").select_option(value="")
    assert "blocker" not in json.loads(panel.locator("pre").inner_text())
    report=json.loads(panel.locator("pre").inner_text())
    assert report["changed_decision"]=="no"
    assert report["runs"][0]["preferred"] and not report["runs"][1]["preferred"]
    assert all(set(row)=={"preferred","route","retries"} for row in report["runs"])
    with page.expect_download() as info:
        panel.locator("button").click()
    assert json.loads(info.value.path().read_text())==report
    assert page.evaluate("calls.length===0")
    if os.getenv("REVIEW_SCREEN"):
        p(".route-review").screenshot(path=os.environ["REVIEW_SCREEN"])
    page.set_viewport_size({"width":375,"height":740})
    assert p(".route-review").evaluate("el=>el.scrollWidth <= el.clientWidth+1")
    assert p(".review-answers").evaluate("el=>el.scrollWidth>el.clientWidth")
    page.keyboard.press("Escape")
    expect(p(".route-review")).to_have_count(0)
    page.set_viewport_size({"width":1280,"height":820})
    page.evaluate("navigate('compare')")
    p("#compare-content").get_by_text("Compare answers blind").click()
    expect(p(".review-answers article")).to_have_count(2)
    page.keyboard.press("Escape")
    expect(p(".route-review")).to_have_count(0)
    page.evaluate("privateChat=true;renderComparison()")
    expect(p("#compare-content .review-feedback")).to_have_count(0)
    assert not errors,errors
    page.close()
    print("PASS same prompt, blind choice, reveal, optional fields, file contents, mobile, private mode")


if __name__ == "__main__":
    assets=Path(__file__).resolve().parents[1]/"web"
    with ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=assets)) as server,sync_playwright() as pw:
        server.request_queue_size=64
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
                verify(browser,f"http://127.0.0.1:{server.server_port}")
        finally:
            server.shutdown()
