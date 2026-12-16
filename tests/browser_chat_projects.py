"""Check project sidebar organization with isolated synthetic conversations."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright, expect
from browser_workbench_chat import FIXTURE, QuietHandler


def verify(browser, base):
    page = browser.new_page(viewport={"width":1440,"height":900}, reduced_motion="reduce")
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror",lambda error: errors.append(str(error)))
    page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base+"/") else r.abort())
    page.add_init_script("("+FIXTURE+")();")
    page.goto(base+"/workbench.html")
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
        localStorage.setItem('halo-theme','dark');
        const titles = ['Redesign portfolio for web','Analyze recent changes','Move to next task',
          'Plan project architecture phase two','Review benchmark file','Remove arrows from dropdown','Another task','Outside'];
        saveLocalRuns(titles.map((goal,i)=>({goal,id:String(i),conversation_id:'demo-'+i,status:'completed',result:'Synthetic answer'})));
        saveChatProjects([{name:'Portfolio',id:'p',repo:'example/demo',folders:['Example','Portfolio'],chats:['chat:demo-0']},
          {name:'Harness',id:'h',chats:titles.slice(1,7).map((_,i)=>'chat:demo-'+(i+1))}]);
    }""")
    page.reload()
    page.wait_for_function("runtimeInfo.runtime === 'local'")
    p = page.locator
    def button(name):
        return page.get_by_role('button',name=name,exact=True)
    p(".project-rows .saved-chat-row").nth(1).click()
    expect(p(".project-rows [aria-current=true]")).to_have_count(1)
    if os.getenv("HALO_PROJECT_SHOT"):
        p(".project-rows .saved-chat-row").first.hover()
        p("#chat-sidebar").screenshot(path=os.environ["HALO_PROJECT_SHOT"])
    expect(p(".project-rows .saved-chat-row:visible")).to_have_count(6)
    button("Show more chats in Harness").click()
    expect(p(".project-rows .saved-chat-row:visible")).to_have_count(7)
    button("Harness").click()
    expect(p(".project-rows .saved-chat-row:visible")).to_have_count(1)
    button("Harness").click()
    p('summary[aria-label="Chat actions: Outside"]').click()
    button("Move to project: Outside").click()
    p('.chat-project-dialog select').select_option(label="Portfolio")
    button("Move").click()
    page.reload()
    expect(p(".project-rows").first).to_contain_text("Outside")
    button("Project tools: Portfolio").click()
    expect(p(".linked-folder")).to_have_count(2)
    if os.getenv("HALO_PROJECT_SHOT"):
        p(".sidebar-project-menu").screenshot(path=os.environ["HALO_PROJECT_SHOT"]+".menu.png")
    button("Edit project").click()
    page.once("dialog",lambda dialog:dialog.accept())
    button("Remove project").click()
    expect(p("#chat-list > .saved-chat-item")).to_have_count(2)
    button("New chat in Harness").click()
    expect(p("#project-draft")).to_contain_text("Harness")
    page.evaluate("""() => {
      installLocalTaskModels(['fixture:latest']);
      routingPool['ollama:fixture:latest']={enabled:true};
      selectedSlots.primary='ollama:fixture:latest';
      form.elements.policy.value='local';
      renderSlotControls();syncForm();
    }""")
    p("#goal").fill("Brand new fixture")
    button("Send request").click()
    page.wait_for_function("!busy && selectedRun?.status==='completed'")
    expect(p(".project-rows")).to_contain_text("Brand new fixture")
    assert not errors, errors
    page.close()
    print("PASS project grouping, active chat, expansion, move, persistence, removal and new chat")


if __name__ == "__main__":
    assets = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=assets)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        with pw.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM")) as browser:
            verify(browser,f"http://127.0.0.1:{server.server_port}")
        server.shutdown()
