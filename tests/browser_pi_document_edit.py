"""Actual Workbench attachment and save-copy UI against a simulated Pi host."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from playwright.sync_api import expect, sync_playwright
from browser_workbench_chat import FIXTURE, QuietHandler


def verify(browser, host, width):
    page = browser.new_page(viewport={"width": width, "height":840}, accept_downloads=True)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(host+"/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();" + """
       window.editRequests=[];
       const base=window.fetch;
       window.fetch=(url, opts)=>{
         if(url==='/api/pi-document-edit') {
           editRequests.push(JSON.parse(opts.body));
           return Promise.resolve(new Response(JSON.stringify({text:'# Corrected draft'})));
         }
         return base(url,opts);
       };
    """)
    page.goto(host+"/workbench.html")
    page.wait_for_function("runtimeInfo.runtime==='local'")
    page.evaluate("""()=>{
      runtimeInfo.pi_document_preview=true;
      runtimeInfo.pi_document_cloud=false;
      providerKeyStore.set('gemini','fixture-key');
      routingPool['gemini:gemini-3.5-flash-lite']={enabled:true};
      strictZeroCostControl.checked=false;
      installLocalTaskModels(['fixture:latest']);
      routingPool['ollama:fixture:latest']={enabled:true};
      pickComposerRoute('ollama:fixture:latest');
    }""")
    page.locator("#attach-document-file").set_input_files(
        {"name":"notes.md","mimeType":"text/markdown","buffer":b"# Draf"})
    page.get_by_role("radio",name="Edit document").check(timeout=3000)
    page.locator("#goal").fill("Correct the title")
    page.evaluate("pickComposerRoute('gemini:gemini-3.5-flash-lite')")
    page.locator("#run-button").click()
    expect(page.get_by_text("Document editing on Windows uses a supported local Ollama model.",exact=False)).to_be_visible()
    assert page.evaluate("editRequests.length===0 && calls.length===0")
    page.evaluate("pickComposerRoute('ollama:fixture:latest')")
    page.locator("#run-button").click()
    result=page.locator("#document-result")
    expect(result.get_by_text("# Corrected draft",exact=True)).to_be_visible()
    assert page.evaluate("""()=>{
      const r=editRequests[0];
      return editRequests.length===1&&r.model==='fixture:latest'&&r.text==='# Draf'&&calls.length===0&&runs.length===0;
    }""")
    with page.expect_download() as d:
        result.get_by_role("button",name="Download edited copy").click()
    assert d.value.suggested_filename=="notes-edited.md"
    assert Path(d.value.path()).read_text(encoding="utf-8")=="# Corrected draft"
    page.close()
    print(f"PASS {width}px: attachment, pinned model, preview, edited copy, no ordinary run")

if __name__=="__main__":
    web=Path(__file__).resolve().parents[1]/"web"
    with ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=web)) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            for width in (390,1440):
                verify(browser,f"http://127.0.0.1:{server.server_port}",width)
            browser.close()
        server.shutdown()
