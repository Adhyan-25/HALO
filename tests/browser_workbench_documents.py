"""Actual Workbench upload, local source evidence and explicit cloud consent, no live traffic."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
from browser_workbench_chat import FIXTURE, QuietHandler


def verify(browser, host, width):
    page = browser.new_page(viewport={"width":width,"height":860},has_touch=width<600,is_mobile=width<600,
                            reduced_motion="reduce")
    page.route("**/*",lambda route: route.continue_() if route.request.url.startswith(host+"/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();" + """
      window.recorded = [];
      const relay=window.fetch;
      window.fetch=(url, options)=>{
        if (url==='/api/record') recorded.push(options?.body);
        return relay(url, options);
      };
    """)
    page.goto(host+"/workbench.html")
    page.wait_for_function("runtimeInfo.runtime==='local'")
    page.evaluate("""() => {
      installLocalTaskModels(['fixture:latest']);
      providerKeyStore.set('gemini','fixture-key');
      routingPool['ollama:fixture:latest']={enabled:true};
      routingPool['gemini:gemini-2.5-flash-lite']={enabled:true};
      selectedSlots.primary='ollama:fixture:latest';
      form.elements.policy.value='local';
      renderSlotControls();syncForm();
    }""")

    def send(text):
        page.locator("#goal").fill(text)
        page.locator("#run-button").click()

    send("Old ordinary chat marker")
    page.wait_for_function("!busy && runs.length===1")
    baseline = page.evaluate("[calls.length, recorded.length, localStorage.getItem(HISTORY_STORAGE_KEY)]")
    page.locator("#composer-tools > summary").press("Enter")
    assert not page.get_by_role("button",name="Attach document (.txt or .md)").is_visible()
    # Exercise retained document behavior directly; the composer no longer exposes it.
    contents=b"Introduction.\r\n\r\nLaunch schedule: Friday.\r\n<script>INERT_TEXT</script>\r\n"
    page.locator("#attach-document-file").set_input_files({"name":"brief.md","mimeType":"text/markdown","buffer":contents})
    assert page.get_by_role("radio",name="Source mode").is_checked()
    assert page.get_by_role("radio",name="Document analysis").is_visible()
    send("Launch schedule")
    region=page.locator("#document-result")
    assert region.get_by_text("brief.md · line 3",exact=True).is_visible()
    assert region.get_by_text("Launch schedule: Friday.",exact=True).is_visible()
    send("INERT TEXT")
    assert region.locator("script").count()==0
    assert region.get_by_text("<script>INERT_TEXT</script>",exact=True).is_visible()
    send("Spaceflight timeline")
    assert region.get_by_text("Insufficient evidence",exact=False).is_visible()
    assert page.evaluate("[calls.length, recorded.length, localStorage.getItem(HISTORY_STORAGE_KEY)]")==baseline

    page.get_by_role("radio",name="Document analysis").check()
    page.locator("#document-model").select_option("gemini:gemini-2.5-flash-lite")
    assert page.get_by_label("I agree to send the attachment",exact=False).is_visible()
    send("Explain this briefly")
    assert "Confirm sending" in page.locator("#notice").inner_text()
    assert page.evaluate("calls.length")==baseline[0]
    page.get_by_label("I agree to send the attachment",exact=False).check()
    send("Explain this briefly")
    region.get_by_role("heading",name="Document analysis",exact=True).wait_for()
    assert page.evaluate("calls.length")==baseline[0]+1
    assert page.evaluate("""() => calls.at(-1).provider==='gemini'
      && calls.at(-1).prompt.includes('Launch schedule: Friday.')
      && !calls.at(-1).prompt.includes('Old ordinary chat marker')
      && calls.at(-1).stage==='solve'""")
    assert not page.get_by_label("I agree to send the attachment",exact=False).is_checked()
    assert page.evaluate("[recorded.length, localStorage.getItem(HISTORY_STORAGE_KEY)]")==baseline[1:]
    assert page.evaluate("innerWidth===document.documentElement.scrollWidth")
    page.screenshot(path=f"/tmp/halo-document-analysis-{width}.png")

    page.get_by_role("button",name="Remove attachment").click()
    assert region.is_hidden()
    page.locator("#attach-document-file").set_input_files({"name":"hidden.pdf","mimeType":"application/pdf","buffer":b"%PDF-1.7"})
    assert "PDFs and Word files" in page.locator("#notice").inner_text()
    page.locator("#attach-document-file").set_input_files({"name":"oversize.txt","mimeType":"text/plain","buffer":b"x"*24577})
    assert "up to 24 KB" in page.locator("#notice").inner_text()
    assert page.evaluate("calls.length")==baseline[0]+1
    page.close()
    print(f"PASS {width} px: upload, exact citations, inert source, insufficient evidence, explicit cloud consent, no attachment history")


if __name__=="__main__":
    web=Path(__file__).resolve().parents[1]/"web"
    with ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=web)) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            for width in (320,390,1440):
                verify(browser,f"http://127.0.0.1:{server.server_port}",width)
            browser.close()
        server.shutdown()
