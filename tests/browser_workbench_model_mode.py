"""Actual Workbench: Smart routing and exact configured pins, with mocked relay only."""
from functools import partial
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from browser_workbench_chat import FIXTURE, QuietHandler


def check(browser, host, width):
    page = browser.new_page(viewport={"width": width, "height": 820}, has_touch=width < 600,
                            is_mobile=width < 600, reduced_motion="reduce")
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(host + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();" + """
      const relay = window.fetch;
      window.fetch = (url, options) => {
        if (url === '/api/relay' && options?.method === 'POST') {
          const request = JSON.parse(options.body);
          if (request.prompt.includes('Synthetic pin failure') || request.model === 'deepseek-r1:latest') {
            calls.push(request);
            return Promise.resolve(new Response(JSON.stringify({error:'Fixture unavailable'}),{status:503}));
          }
        }
        return relay(url, options);
      };
    """)
    page.goto(host + "/workbench.html")
    page.wait_for_function("typeof runtimeInfo !== 'undefined' && runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
      installLocalTaskModels(['fixture:latest']);
      providerKeyStore.set('gemini','fixture-key');
      providerKeyStore.set('openrouter','fixture-key');
      providerKeyStore.set('anthropic','connected-but-not-configured');
      routingPool['ollama:fixture:latest']={enabled:true};
      routingPool['gemini:gemini-2.5-pro']={enabled:true};
      renderSlotControls();syncForm();
    }""")

    def open_picker():
        page.locator("#primary-trigger").focus()
        page.keyboard.press("Enter")
        page.get_by_role("dialog", name="Choose how to answer").wait_for()

    def choose(model_id):
        page.locator(f'#model-results [data-model-id="{model_id}"]').press("Enter")
        assert page.locator("#model-picker").is_hidden()

    def send(message, expected_status="completed"):
        page.locator("#goal").fill(message)
        page.locator("#run-button").click()
        page.wait_for_function("(state) => !busy && selectedRun?.status === state", arg=expected_status)

    assert page.locator("#library-provider").evaluate("el => getComputedStyle(el).appearance === 'auto'")
    changes = page.locator(".conversation-model-change")
    assert page.locator(".chat-start").is_hidden()
    assert page.locator(".welcome canvas, .welcome img").count() == 0
    page.locator("#browse-prompts").click()
    library = page.locator("#task-templates")
    search = library.get_by_placeholder("Search templates")
    assert library.locator(".template-list button").count() == 12
    assert library.evaluate("el=>el.scrollWidth<=el.clientWidth")
    page.locator("#skills-open").click()
    skill = page.locator("#skill-library")
    assert skill.evaluate("el => el.scrollWidth <= el.clientWidth")
    page.locator("#skills-file").set_input_files({"name":"SKILL.md","mimeType":"text/markdown",
        "buffer":b"---\nname: Weekly review\n---\nSummarize for {{audience}}."})
    page.get_by_label("audience", exact=True).fill("Private fixture")
    page.locator("#skills-save").click()
    assert "Private fixture" not in page.evaluate("JSON.stringify(localStorage)")
    assert page.locator("#skills-name").input_value() == "Weekly review"
    assert page.get_by_label("audience", exact=True).input_value() == "Private fixture"
    with page.expect_download() as export:
        page.locator("#skills-export").click()
    assert "Private fixture" not in export.value.path().read_text()
    assert "{{audience}}" in export.value.path().read_text()
    page.locator("#skills-close").click()
    page.locator("#skills-open").click()
    assert page.locator("#skills-body").input_value() == "Summarize for {{audience}}."
    page.get_by_label("audience", exact=True).fill("engineers")
    page.locator("#skills-insert").click()
    assert page.locator("#goal").input_value() == "Instructions:\nSummarize for engineers."
    assert page.evaluate("calls.length===0")
    page.locator("#goal").fill("")
    page.keyboard.press("Control+k")
    page.locator("#jump input").fill("my skills")
    page.keyboard.press("Enter")
    page.locator("#skills-delete").click()
    page.locator("#skills-delete").click()
    assert page.evaluate("!localStorage.getItem('halo.skills.v1')")
    page.locator("#skills-close").click()
    page.locator("#browse-prompts").click()
    search.fill("no-result-fixture")
    assert library.get_by_text("Insert into request").is_disabled()
    search.fill("bug")
    assert library.locator("h3").inner_text() == "Diagnose a bug"
    library.get_by_text("Insert into request").click()
    assert page.locator("#goal").input_value().startswith("Help isolate")
    assert page.evaluate("document.activeElement.id==='goal' && calls.length===0")
    page.keyboard.press("Control+k")
    page.locator("#jump input").fill("task templates")
    page.keyboard.press("Enter")
    search.fill("quiz")
    library.get_by_text("Insert into request").click()
    assert "Create five questions" in page.locator("#goal").input_value()
    assert page.locator("#goal").input_value().startswith("Help isolate")
    page.locator("#goal").fill("")
    for example in page.locator(".chat-examples button").all():
        example.press("Enter")
        assert page.locator("#goal").input_value() == example.get_attribute("data-example")
        assert page.locator(".chat-examples").is_hidden()
        assert page.evaluate("document.activeElement.id === 'goal' && calls.length === 0")
        page.locator("#goal").fill("")
    open_picker()
    assert page.locator('#model-results [aria-pressed="true"]').get_attribute("data-model-id") == "smart-routing"
    label = page.locator('#model-results [data-model-id="ollama:fixture:latest"] .model-evidence').inner_text()
    assert "sha256:" not in label
    assert page.locator("#browse-models").evaluate("""button =>
        button.getBoundingClientRect().bottom <= button.closest("dialog").getBoundingClientRect().bottom""")
    assert "Ready for chat" in label and "Tools not tested" in label and "Vision not tested" in label
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert page.locator('#model-results [data-model-id^="anthropic:"]').count()
    assert page.locator('#model-results [data-model-id="openrouter:openrouter/free"]').count()
    page.screenshot(path=f"/tmp/halo-model-mode-{width}.png")
    page.get_by_role("button", name="Favorite fixture:latest", exact=True).press("Enter")
    page.get_by_role("button", name="Favorite Gemini 2.5 Pro", exact=True).press("Enter")
    choose("ollama:fixture:latest")
    assert page.locator("#primary-label").inner_text() == "fixture:latest"
    page.locator("#goal").fill("/agent Local only")
    page.locator("#run-button").click()
    assert page.evaluate("calls.length===0 && !busy")
    # A pinned model is a plain answer even if default advanced strategy is planned.
    page.evaluate("document.querySelector('#task-strategy').value='planned'")
    send("Private local fixture")
    assert page.evaluate("calls.length === 1 && calls[0].provider === 'ollama' && calls[0].stage === 'reply'")
    send("Who are you?")
    assert page.evaluate("""() => calls.length===2 && calls[1].provider==='ollama'
      && JSON.parse(calls[1].prompt.split(String.fromCharCode(10))[1]).prior_turns[0].user==='Private local fixture'""")

    assert changes.count() == 0
    page.keyboard.press("Control+Alt+p")
    assert page.evaluate("chatTurns[0]?.goal === 'Private local fixture' && chatTurns[1]?.goal === 'Who are you?'")
    assert "Gemini 2.5 Pro" in page.locator("#primary-label").inner_text()
    assert page.evaluate("selectedSlots.primary") == "ollama:fixture:latest"
    page.evaluate("runtimeInfo.pi_agent = true")
    page.locator("#goal").fill("/agent Cloud pin must stay blocked")
    page.locator("#run-button").click()
    assert page.evaluate("calls.length===2 && !busy")
    assert changes.count() == 0  # Selection alone is not a transcript event.
    send("Separate cloud question")
    cloud_notice = "Model changed from fixture:latest to Gemini 2.5 Pro."
    assert changes.all_inner_texts() == [cloud_notice]
    assert page.locator("#conversation-prompt").locator(".conversation-model-change + .conversation-user-message").inner_text().startswith("Separate cloud question")
    assert page.evaluate("""() => calls.length===3 && calls[2].provider==='gemini'
      && calls[2].stage==='reply' && !calls[2].prompt.includes('prior_turns')
      && !calls[2].prompt.includes('Private local fixture')""")
    send("Synthetic pin failure", "failed")
    assert changes.all_inner_texts() == [cloud_notice]
    assert page.evaluate("calls.length===4 && calls.at(-1).provider==='gemini'")

    page.evaluate("strictZeroCostControl.checked=true; strictZeroCostControl.dispatchEvent(new Event('change'));")
    open_picker()
    assert page.locator('#model-results [data-model-id="gemini:gemini-2.5-pro"]').count() == 0
    assert page.locator('#model-results [data-model-id="openrouter:openrouter/free"]').count()
    assert "Gemini" not in page.locator("#model-results").inner_text()
    assert "Connect Groq" not in page.locator("#model-results").inner_text()
    page.keyboard.press("Escape")
    send("Blocked in zero-cost mode", "failed")
    assert page.evaluate("calls.length===4")
    page.evaluate("strictZeroCostControl.checked=false; document.querySelector('#task-strategy').value='auto';")

    open_picker()
    choose("smart-routing")
    assert page.locator("#primary-label").inner_text() == "Smart routing"
    send("A new smart routing question")
    smart_notice = "Switched from Gemini 2.5 Pro to Smart routing."
    assert changes.all_inner_texts() == [cloud_notice, smart_notice]
    assert page.evaluate("""() => calls.length===6 && calls[4].stage==='solve' &&
      calls[5].stage==='assess' && !calls[4].prompt.includes('prior_turns') &&
      !calls[4].prompt.includes('Separate cloud question')""")
    page.locator("#new-chat" if width < 760 else "#sidebar-new-chat").click()
    assert changes.count() == 0
    if width < 760:
        page.locator("#workbench-menu-open").click()
    page.locator("#chat-list").get_by_role("button", name="Private local fixture").click()
    assert changes.all_inner_texts() == [cloud_notice, smart_notice]
    page.locator("#new-chat" if width < 760 else "#sidebar-new-chat").click()
    page.evaluate("""() => {
      runtimeInfo.local_models=['deepseek-r1:latest','fixture:latest'];
      installLocalTaskModels(runtimeInfo.local_models);
      routingPool['ollama:deepseek-r1:latest']={enabled:true};
      selectedSlots.primary='ollama:deepseek-r1:latest';
      renderSlotControls();syncForm();
    }""")
    open_picker()
    assert "3 ready" in page.locator('#model-results [data-model-id="smart-routing"]').inner_text()
    choose("smart-routing")
    send("Hi")
    assert page.evaluate("""() => calls.slice(6).map(r => r.model).join() ===
      'deepseek-r1:latest,fixture:latest' && calls.slice(6).every(r => r.provider==='ollama')""")
    page.locator("#new-chat" if width < 760 else "#sidebar-new-chat").click()
    open_picker()
    choose("ollama:deepseek-r1:latest")
    send("Hi", "failed")
    assert page.evaluate("calls.length===9 && calls.at(-1).model==='deepseek-r1:latest'")
    page.evaluate("""() => {
      for (const model of taskModels("adaptive")) routingPool[model.id] = {enabled:false};
      renderSlotControls();
    }""")
    open_picker()
    assert "Ready for chat" in page.locator('[data-model-id="ollama:fixture:latest"] .model-evidence').inner_text()
    assert "No eligible models in pool" in page.locator('[data-model-id="smart-routing"]').inner_text()
    choose("smart-routing")
    assert "Routing pool" in page.locator("#notice").inner_text()
    open_picker()
    choose("ollama:fixture:latest")
    assert page.locator("#notice").is_hidden()
    page.close()
    print(f"PASS {width}: keyboard, configured pins, direct cloud/local, privacy and Smart routing restore")


def check_assignment_evidence(browser, host, cutoff=False):
    page = browser.new_page()
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(host + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")(); const fixtureCutoff = " + str(cutoff).lower() + ";" + """
      const relay = window.fetch;
      const version = "sha256:" + "a".repeat(64);
      function json(data) { return Promise.resolve(new Response(JSON.stringify(data))); }
      window.fetch = (url, options) => {
        if (url === "/api/models?scope=ollama-versions") return json({local_model_versions:{"second:latest":version}});
        if (url === "/api/relay" && options?.method === "POST") {
          const request = JSON.parse(options.body);
          if (request.stage === "plan") {
            calls.push(request);
            return json({model:request.model,text:JSON.stringify({steps:[
              {id:"outline",title:"Outline",instruction:"Outline the response.",depends_on:[],criteria:["Clear outline"],effort:"low"},
              {id:"draft",title:"Draft",instruction:"Write the response.",depends_on:["outline"],criteria:["Uses the outline"],effort:"high"}
            ]})});
          }
          if (fixtureCutoff && request.stage === "solve" && request.model === "second:latest") {
            calls.push(request);
            return json({model:request.model,stop_reason:"output-limit",input_tokens:20,output_tokens:10,
              text:JSON.stringify({answer:"Incomplete fixture draft",handoff:"Do not send this draft"})});
          }
        }
        return relay(url, options);
      };
    """)
    page.goto(host + "/workbench.html")
    page.wait_for_function("typeof runtimeInfo !== 'undefined' && runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
      runtimeInfo.local_models=['first:latest','second:latest'];
      installLocalTaskModels(runtimeInfo.local_models);
      for (const model of runtimeInfo.local_models) routingPool['ollama:'+model]={enabled:true};
      document.querySelector('#task-strategy').value='planned';
      form.elements.policy.value='adaptive';
      routingPrefs.save({...routingPrefs.get(), learn:true});
      workbenchContractEvidence.set('ollama:second:latest',{
        kind:'workbench-contract',provider:'ollama',model:'second:latest',
        version:'sha256:'+'a'.repeat(64),state:'passed',at:Date.now()
      });
    }""")
    page.locator("#goal").fill("Plan a synthetic itinerary and draft it.")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status === 'completed'")
    solves = page.evaluate("calls.filter(call=>call.stage==='solve').map(({model,prompt})=>({model,prompt}))")
    expected = ["first:latest", "second:latest"] + (["first:latest"] if cutoff else [])
    assert [call["model"] for call in solves] == expected, solves
    assert "Fixture handoff" in solves[1]["prompt"]
    if cutoff:
        assert "Fixture handoff" in solves[2]["prompt"]
        assert "Do not send this draft" not in solves[2]["prompt"]
        assert page.evaluate("selectedRun.steps.some(step => step.error_code === 'OUTPUT_LIMIT')")
    page.close()
    print("PASS planned Smart continues after cutoff" if cutoff else
          "PASS planned Smart uses exact recent answer evidence and passes the completed dependency")


def check_specialties(browser, host):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(host + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();")
    page.goto(host + "/workbench.html")
    page.wait_for_function("typeof runtimeInfo !== 'undefined' && runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
      runtimeInfo.local_models=['first:latest','second:latest'];
      installLocalTaskModels(runtimeInfo.local_models);
      for (const model of taskModels("adaptive")) routingPool[model.id]={enabled:false};
      for (const model of runtimeInfo.local_models) routingPool['ollama:'+model]={enabled:true};
      renderRoutingPool();
      pickComposerRoute(null);
    }""")
    select = page.locator("#routing-pool .pool-model").filter(has_text="second:latest").locator("select")
    select.evaluate("""el => {
      el.value="writing";
      el.dispatchEvent(new Event("change", {bubbles:true}));
      renderRoutingPool();
    }""")
    assert select.input_value() == "writing"
    page.locator("#goal").fill("Extract the city from City: Kyoto. Then write an invitation.")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status === 'completed'")
    assert page.evaluate("calls.filter(c=>c.stage==='solve').map(c=>c.model)") == ["first:latest","second:latest"]
    assert page.evaluate("selectedRun.steps.some(s=>s.skill==='writing' && s.reason.includes('preferred model'))")
    assert page.evaluate("calls.filter(c=>c.stage==='solve')[1].prompt.includes('Fixture handoff')")
    page.close()
    print("PASS Smart model preferences, ordered tasks and handoff")


def check_ram_engine(browser, host):
    page = browser.new_page(viewport={"width": 320, "height": 820})
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(host + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();" + """
      const base = window.fetch;
      let state = 'off', models = [];
      window.fetch = async (url, opts) => {
        const json = data => new Response(JSON.stringify(data));
        if (url === '/api/relay' && !opts?.method) return json({runtime:'local',desktop:true,local_models:[],pi_engine:true,pi_agent:true,pi_projects:true});
        if (url === '/api/project-folder') {
          window.folderOpened=true;
          return json({name:'Sample',id:'test-folder'});
        }
        if (url === '/api/team-decision') {
          window.decision=JSON.parse(opts.body);
          return json({ok:true});
        }
        if (url === '/api/pi-agent') {
          window.teamCall=JSON.parse(opts.body);
          const result={text:"Plan complete",agent:{modelCalls:1,toolCalls:0},model:teamCall.modelId,
            input_tokens:20,output_tokens:5,actions:[{reviewer:"Test reviewer",findings:"Check invalid inputs"}]};
          return new Response(new ReadableStream({start(controller) {
            const emit=value=>controller.enqueue(new TextEncoder().encode(JSON.stringify(value)+"\\n"));
            if (teamCall.workflow === 'chat') {
              emit({index:0,phase:"generating",tools:0});
              emit({index:1,phase:"generating",tools:0});
              if (teamCall.pauseBeforeLead) emit({index:-1,checkpoint:"fixture",workflow:"chat",notes:["A: Compare sites","B: Check dates"]});
              window.finishTeam=()=>{emit({result});controller.close();};
              return;
            }
            if(teamCall.team.resume) {emit({result});controller.close();return;}
            window.pauseProject=()=>emit({index:-1,checkpoint:"project",workflow:teamCall.workflow,
              stamp:"a".repeat(64),versions:[{"F:hello.txt":"b".repeat(64)},{"F:omit.txt":"c".repeat(64)}],notes:["Keep this","Omit this"]});
            emit({index:0,phase:"approval",tools:0});
            emit({index:1,phase:"generating",tools:1});
            emit({index:2,phase:"gpu-ram",tools:0});
            window.sampleMemory=(ram,vram)=>emit({index:-1,resources:{
              ram:[ram,8192],vram,disk:[20480,102400],models:[{
                model:teamCall.team.agents[2].modelId,mode:"ram",ram:345,vram:134,mapped:0,shared:true,pending:true
              }]}});
            window.sampleMemory(4096,null);
            window.redistribute=()=>{
              emit({index:2,phase:"rebalancing",tools:0});
              window.sampleMemory(3072,[1350,4096]);
            };
            window.finishTeam=()=>{emit({result});controller.close();};
          }}),{headers:{"Content-Type":"application/x-ndjson"}});
        }
        if (url === '/api/models') return json({local_models:[],magnitude_models:models});
        if (url !== '/api/ram-engine') return base(url,opts);
        const {action} = JSON.parse(opts.body);
        if (action === 'placement') return json({state:'placement',active:models.find(row=>row.provider==='ssd'),needed:11,ram:5,vram:3,gpu:'GPU',gpuFits:false,ramFits:false});
        if (action === 'team-files' || action === 'team-add') return json({state:'team-files', available:5,
          files:[{name:'Small', id:'local:ssd-'+'a'.repeat(24),size:1e9},
                 {name:'Big', id:'local:ssd-'+'b'.repeat(24),size:10e9}]});
        if (action === 'folder') models=[{id:'local:fixture',name:'Tiny fixture',context:8192,ram:2.5,vram:1.2,loaded:true}];
        if (['start','cpu','folder'].includes(action)) state = 'running';
        if (action === 'download') state = 'downloading';
        if (action === 'cancel') state = state === 'transferring' ? 'off' : 'running';
        if (action === 'stop') { state = 'off'; models = []; }
        const file = {id:'local:ssd-123',name:'Large GGUF',context:2048,size:23000000000};
        if (action === 'ssd-cpu' && JSON.parse(opts.body).parallel === 3 && JSON.parse(opts.body).model === file.id) {
          state='running';
          models=[{...file,provider:'ssd'}];
        }
        const catalog = [{name:"Huge",repo:"owner/model",revision:"test",parts:9,size:404e9,saved:0},
                         {name:"Large",repo:"owner/model",revision:"test",parts:5,size:142e9,saved:0}];
        if (action === 'ssd-download' && JSON.parse(opts.body).model === 'Large') state = 'transferring';
        if (state === 'transferring') return json({state,transfer:{name:"Large",size:142e9,received:1e9}});
        return json({state,available:5,progress:15,models,files:[file],ssd:true,catalog,drive:'C:',free:180e9,
          mapped:models[0]?.provider === 'ssd' ? file : null});
      };
    """)
    page.goto(host + "/workbench.html")
    page.wait_for_function("typeof runtimeInfo !== 'undefined' && runtimeInfo.desktop")
    page.wait_for_function("window.haloReady")
    page.locator("#primary-trigger").click()
    page.locator("#model-search").fill("Big")
    page.locator("#model-results button", has_text="Big").first.click()
    page.locator("#local-rows button", has_text="Run from SSD").wait_for()
    for label in ("Run on GPU", "Load in RAM"):
        button = page.locator("#local-rows button", has_text=label)
        assert button.is_disabled() and "11 GiB" in button.inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.keyboard.press("Escape")
    page.locator("#local-open").click()
    page.locator("#local-rows button", has_text="Download a model").click()
    page.wait_for_function("document.querySelector('#ram-library').open")
    page.locator("#ram-library summary").click()
    page.locator("#ram-cpu").click()
    page.locator("#ram-toggle", has_text="Stop engine").click()
    page.locator("#ram-toggle", has_text="Start engine").click()
    page.locator("#ram-download").click()
    page.locator("#ram-toggle", has_text="Cancel download").click()
    page.locator("#ram-folder").click()
    page.locator("#ram-chat").wait_for()
    assert "Allocated 2.5 GiB RAM + 1.2 GiB VRAM" in page.locator("#ram-status").inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#ram-chat").click()
    assert page.evaluate("composerPinnedId==='magnitude:local:fixture' && !document.querySelector('#workbench').hidden")
    page.evaluate("navigate('models')")
    page.locator("#ram-toggle", has_text="Stop engine").click()
    page.wait_for_function("runtimeInfo.magnitude_models.length===0")
    assert page.locator("#ram-choices").is_hidden()
    page.locator("#ram-library summary").click()
    assert page.locator("#ram-get").is_disabled()
    page.locator("#ram-catalog").select_option("Large")
    assert page.locator("#ram-get").is_enabled()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#ram-get").click()
    page.locator("#ram-toggle", has_text="Pause download").click()
    page.locator("#ram-ssd .project-help summary").click()
    page.locator("#ram-no-gpu").check()
    page.locator("#ram-parallel").select_option("3")
    assert page.locator("#ram-resident").is_disabled()
    page.locator("#ram-load").click()
    page.wait_for_function("composerPinnedId==='ssd:local:ssd-123' && !document.querySelector('#workbench').hidden")
    assert "23.00 GB mapped" in page.locator("#ram-status").inner_text()
    assert page.locator("#ram-folder").is_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#local-open").click()
    page.locator("#local-done").click()
    page.locator("#goal").fill("Plan a picnic")
    page.locator("#primary-trigger").click()
    page.locator('#model-results [data-model-id="ssd:local:ssd-123"]').click()
    page.locator("#local-done").click()
    assert page.locator("#goal").input_value() == "Plan a picnic"
    assert page.evaluate("composerPinnedId==='ssd:local:ssd-123' && !getModelById(composerPinnedId).isCloud")
    page.locator("#composer-tools summary").click()
    page.locator("#choose-team").click(timeout=6000)
    page.locator("#team-count").wait_for()
    assert page.locator("#project-workflow").input_value() == "review"
    assert page.evaluate("!window.folderOpened && !projectFolder")
    assert page.locator("#project-workflow").is_hidden()
    page.locator("#team-kits summary").click()
    page.locator("#kit-apply").click()
    assert page.locator("#team-count").input_value() == "3"
    assert page.locator("#team-limit").input_value() == "2"
    def load_tasks(content):
        page.locator("#kit-file").set_input_files({"name":"tasks.json", "mimeType":"application/json", "buffer":content})
    load_tasks(b'[""]')
    page.locator("#kit-note", has_text="Choose a JSON").wait_for()
    load_tasks(b'["Review A","Review B"]')
    page.locator("#kit-preview", has_text="Review B").wait_for()
    assert page.locator("#team-count").input_value() == "3"
    page.locator("#kit-apply").click()
    assert page.get_by_label("Agent 2 task").input_value() == "Review B"
    with page.expect_download() as saved:
        page.locator("#kit-save").click()
    assert __import__("json").loads(saved.value.path().read_text()) == ["Review A","Review B"]
    page.locator("#team-kits summary").click()
    page.locator("#team-pause").check()
    page.get_by_label("Agent 1 task").fill("Check edge cases")
    page.locator("#team-done").click()
    assert page.locator("#goal").evaluate("el=>el===document.activeElement")
    page.locator("#goal").fill("Plan a picnic")
    page.locator("#run-button").click()
    page.wait_for_function("window.teamCall?.workflow==='chat'")
    assert page.evaluate("!window.folderOpened && !teamCall.cli && !('project' in teamCall)")
    assert page.evaluate("teamCall.team.agents[0].task==='Check edge cases' && teamCall.team.parallel===2")
    page.locator("#team-chat-progress .team-progress[data-phase=generating]").first.wait_for(timeout=5000)
    page.get_by_text("A: Compare sites").wait_for(timeout=4000)
    assert page.locator("#team-chat-progress .team-progress[data-phase=paused]").count() == 1
    assert page.locator(".team-completion").evaluate("el=>el.max===3")
    page.locator(".team-activity summary").click()
    page.get_by_label("Filter activity by agent").select_option("-1")
    assert page.locator(".team-activity li:visible strong").all_inner_texts() == ["Lead","Lead"]
    assert "Compare sites" not in page.locator(".team-activity").inner_text()
    page.get_by_label("Optional direction for the lead").fill("Prefer Saturday")
    page.get_by_label("B: Check dates").uncheck()
    with page.expect_download() as checkpoint:
        page.get_by_role("button", name="Download checkpoint").click()
    path = checkpoint.value.path()
    assert __import__("json").loads(path.read_text()) == dict(format="halo-chat-1", goal="Plan a picnic",
        notes=["A: Compare sites"], direction="Prefer Saturday")
    page.get_by_role("button", name="Continue with lead").click()
    page.wait_for_function("window.decision?.direction==='Prefer Saturday' && decision.token==='fixture' && decision.decision==='continue'")
    page.evaluate("finishTeam()")
    page.wait_for_function("!busy && selectedRun?.result==='Plan complete'")
    assert page.locator("#team-chat-progress .team-progress[data-phase=done]").count() == 3
    assert page.locator(".team-completion").evaluate("el=>el.value===3")
    assert page.locator(".team-heading h3").inner_text() == "Team finished"
    assert page.locator(".team-activity li:visible").first.inner_text().endswith("Done")
    assert page.locator("#goal").input_value() == ""
    page.locator("#team-setup summary").first.click()
    page.locator("#resume-file").set_input_files({"name":"bad.json","mimeType":"application/json","buffer":b"{}"})
    page.get_by_text("Choose a HALO chat checkpoint", exact=False).wait_for()
    page.locator("#resume-file").set_input_files({"name":"saved.json","mimeType":"application/json","buffer":path.read_bytes()})
    page.get_by_label("Direction for resumed lead").fill("Prefer Sunday")
    assert page.evaluate("!teamCall.team.resume")
    page.get_by_role("button", name="Run lead only").click()
    page.wait_for_function("teamCall.team.resume?.[0]==='A: Compare sites'")
    assert page.evaluate("teamCall.team.agents.length===0 && teamCall.team.direction==='Prefer Sunday' && !teamCall.pauseBeforeLead && !teamCall.cli && !teamCall.project")
    page.evaluate("finishTeam()")
    page.wait_for_function("!busy")
    page.locator("#team-choose-folder").click()
    page.wait_for_function("!document.querySelector('#team-setup').hidden")
    page.locator("#team-setup").evaluate("el=>el.open=true")
    page.wait_for_function("projectFolder?.name === 'Sample'")
    assert page.get_by_label("Agent 1 task").input_value() == "Check edge cases"
    assert page.locator("#team-count").input_value() == page.locator("#team-limit").input_value() == "2"
    page.evaluate("""() => {
      runtimeInfo.local_models = ["other:7b"];
      runtimeInfo.local_model_versions = {"other:7b":"sha256:"+"1".repeat(64)};
      installLocalTaskModels(runtimeInfo.local_models);
    }""")
    page.locator("#team-count").select_option("6")
    assert page.locator("#team-limit").input_value() == "6"
    page.locator("#team-limit").select_option("2")
    page.get_by_label("Agent 2 model").select_option("ollama:other:7b")
    page.get_by_label("Agent 2 task").fill("Check dates")
    page.locator("#team-add").click()
    page.get_by_label("Agent 3 model").select_option(label="Small / GGUF")
    page.get_by_label("Agent 3 loading mode").select_option("ram")
    page.get_by_label("Agent 4 model").select_option(label="Big / GGUF")
    assert page.get_by_label("Agent 4 loading mode").input_value() == "auto"
    assert page.get_by_label("Agent 4 loading mode").locator("option[value=ram]").is_disabled()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#goal").fill("Review the tests")
    page.locator("#run-button").click()
    page.locator('.team-progress[data-phase="approval"]').wait_for(timeout=8000)
    assert page.locator('.team-progress[data-phase="queued"]').count() == 4
    assert "other:7b" in page.locator('.team-progress[data-phase="generating"]').inner_text()
    assert page.evaluate("teamCall.team.parallel===2 && teamCall.team.agents[1].task==='Check dates'")
    assert page.evaluate("teamCall.team.agents[1].expectedDigest==='sha256:'+'1'.repeat(64)")
    assert page.evaluate("teamCall.team.gpu && teamCall.team.agents[2].mode==='ram' && teamCall.team.agents[3].mode==='auto'")
    assert "GPU auto + RAM" in page.locator(".team-board").inner_text()
    assert page.evaluate("teamCall.team.agents[2].modelId!==teamCall.team.agents[3].modelId")
    meters = page.locator(".team-meters")
    assert "Unavailable" in meters.inner_text()
    assert "4.0 GiB / 8.0 GiB" in meters.inner_text()
    page.evaluate("redistribute()")
    page.locator(".team-progress[data-phase=rebalancing]").wait_for(timeout=8000)
    assert "3.0 GiB / 8.0 GiB" in meters.inner_text()
    assert "1.3 GiB / 4.0 GiB" in meters.inner_text()
    assert "134 MiB VRAM" in page.locator(".team-usage:visible").inner_text()
    assert "Memory change pending" in page.locator(".team-usage:visible").inner_text()
    page.locator(".team-resources summary").click()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("teamCall.pauseBeforeLead")
    page.evaluate("pauseProject()")
    page.get_by_label("Omit this").uncheck()
    assert not page.get_by_role("button", name="Build with approvals").count()
    save = page.get_by_role("button",name="Save project checkpoint")
    assert save.is_disabled()
    page.get_by_label("Optional direction for the lead").fill("password=example")
    page.get_by_label("I checked the goal").check()
    assert save.is_disabled()
    page.get_by_label("Optional direction for the lead").fill("Check tests")
    page.get_by_label("I checked the goal").check()
    with page.expect_download() as saved:
        save.click()
    project_file = saved.value.path().read_bytes()
    data = __import__("json").loads(project_file)
    assert data == dict(format="halo-project-1",goal="Review the tests",notes=["Keep this"],
                        direction="Check tests",stamp="a"*64,versions={"F:hello.txt":"b"*64})
    page.get_by_role("button", name="Continue read-only").click()
    page.wait_for_function("decision.token==='project' && decision.include.join() === 'true,false'")
    page.evaluate("finishTeam()")
    page.get_by_text("Last reading", exact=False).first.wait_for(timeout=8000)
    assert not page.locator(".team-usage:visible").count()
    assert page.locator('.team-progress[data-phase="done"]').count() == 7
    assert page.evaluate("teamCall.workflow==='review' && teamCall.project==='test-folder'")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#goal").fill("")
    page.locator("#team-setup").evaluate("el=>el.open=true")
    page.locator("#resume-file").set_input_files({"name":"resume.json","mimeType":"application/json","buffer":project_file})
    assert "hello.txt" in page.locator("#resume-preview").inner_text()
    page.get_by_label("Direction for resumed lead").fill("Check regressions")
    page.get_by_role("button",name="Check versions and run read-only").press("Enter")
    page.wait_for_function("teamCall.team.resume && !busy", timeout=5000)
    assert page.evaluate("teamCall.workflow==='review' && !teamCall.pauseBeforeLead && !teamCall.team.agents.length && teamCall.team.direction==='Check regressions'")
    page.locator("#remove-project").click()
    page.evaluate("navigate('models')")
    page.locator("#ram-toggle").click()
    page.wait_for_function("runtimeInfo.magnitude_models.length===0")
    page.close()
    print("PASS RAM and SSD engines, download cancellation, folder, pin and stop")


def check_gguf_cutoff(browser, host):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(host + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();" + """
      const relay=window.fetch;
      const model={id:'local:ssd-example',provider:'ssd',name:'Test GGUF',context:2048};
      window.fetch=(url,options)=>{
        if(url==='/api/models') return Promise.resolve(Response.json({local_models:[],magnitude_models:[model]}));
        if(url==='/api/relay' && options?.method==='POST'){
          const body=JSON.parse(options.body);
          calls.push(body);
          return Promise.resolve(Response.json({model:body.model,input_tokens:12,output_tokens:512,
            text:calls.length===1?'FIRST '+ 'detail '.repeat(300)+'LAST WORDS':'The next paragraph.',
            stop_reason:calls.length===1?'output-limit':null}));
        }
        return relay(url,options);
      };
    """)
    page.goto(host + "/workbench.html")
    page.wait_for_function("typeof runtimeInfo !== 'undefined' && runtimeInfo.runtime === 'local'")
    page.evaluate("refreshInstalledTaskModels()")
    page.locator("#primary-trigger").click()
    page.locator('[data-model-id="ssd:local:ssd-example"]').click()
    page.locator("#goal").fill("Explain long lists.")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status==='partial'", timeout=7000)
    assert "LAST WORDS" in page.locator(".result-ticket").inner_text()
    resume = page.get_by_role("button", name="Continue reply", exact=True)
    page.locator("#goal").fill("My unsent draft")
    resume.click()
    assert page.locator("#goal").input_value() == "My unsent draft" and page.evaluate("calls.length") == 1
    page.locator("#goal").fill("")
    resume.click()
    page.wait_for_function("!busy && selectedRun?.status==='completed'", timeout=7000)
    assert page.evaluate("calls.length===2 && calls[1].provider==='ssd' && calls[1].model===calls[0].model")
    assert page.evaluate("calls[1].prompt.includes('LAST WORDS') && !calls[1].prompt.includes('FIRST')")
    assert page.evaluate("calls[1].max_output_tokens>=320 && document.documentElement.scrollWidth<=innerWidth")
    page.locator(".result-ticket").get_by_text("The next paragraph.", exact=True).wait_for()
    page.close()
    print("PASS local GGUF partial answer, draft protection and pinned continuation")


def check_magnitude(browser, host):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(host + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();" + """
      const relay=window.fetch;
      window.fetch=(url,options)=>{
        if(url==="/api/models") return Promise.resolve(new Response(JSON.stringify({
          local_models:[],magnitude_models:[{id:"local:fixture",name:"Liquid fixture",context:8192}]
        })));
        return relay(url,options);
      };
    """)
    page.goto(host + "/workbench.html")
    page.wait_for_function("typeof runtimeInfo !== 'undefined' && runtimeInfo.runtime === 'local'")
    page.evaluate("""async () => {
      await refreshInstalledTaskModels();
      routingPrefs.save({...routingPrefs.get(),privacy:'local-only'});
      strictZeroCostControl.checked=true;
    }""")
    page.locator("#primary-trigger").click()
    option = page.locator('[data-model-id="magnitude:local:fixture"]')
    assert "Magnitude" in option.inner_text()
    option.click()
    page.locator("#goal").fill("Give a short answer.")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status==='completed'")
    assert page.evaluate("calls.map(c=>[c.provider,c.model,c.stage,c.strict_zero_cost])") == [
        ["magnitude", "local:fixture", "reply", True]]
    assert page.evaluate("!calls[0].api_key && selectedRun.metrics.cloud_calls===0")
    assert page.evaluate("taskModels('local')[0].contextTokens===8192")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.close()
    print("PASS Magnitude refresh, local-only picker, strict direct dispatch and context")


def check_parallel(browser, host):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(host + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();" + r"""
      const relay = window.fetch;
      window.groups = [];
      window.fetch = async (url, options) => {
        if (url === "/api/relay" && options?.method === "POST" && JSON.parse(options.body).stage === "solve") {
          groups.push(options.headers["X-HALO-Parallel"]);
          const response = await relay(url, options);
          if (JSON.parse(options.body).provider === "gemini") {
            await new Promise(resolve=>window.finishCloud=resolve);
            return response;
          }
          return new Response(JSON.stringify({phase:"connecting"})+"\n"+JSON.stringify({result:await response.json()})+"\n",
            {headers:{"Content-Type":"application/x-ndjson"}});
        }
        return relay(url,options);
      };
    """)
    page.goto(host + "/workbench.html")
    page.wait_for_function("typeof runtimeInfo !== 'undefined' && runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
      runtimeInfo.parallel_solves=true;
      providerKeyStore.set('gemini','fixture-key');
      for (const model of taskModels('adaptive')) routingPool[model.id]={enabled:false};
      routingPool['ollama:fixture:latest']={enabled:true,specialty:'extraction'};
      routingPool['gemini:gemini-3.5-flash-lite']={enabled:true,specialty:'calculation'};
      pickComposerRoute(null);
    }""")
    page.locator("#goal").fill("In parallel: Extract the city from City Kyoto; Calculate 7 times 6.")
    page.evaluate("openPreflight()")
    assert "Two independent steps" in page.locator("#preflight-content").inner_text()
    page.evaluate("document.querySelector('#preflight').close()")
    page.locator("#run-button").click()
    page.wait_for_function("window.finishCloud && usageProgress.steps[0].status==='ok'")
    assert page.evaluate("groups.length===2 && !!groups[0] && groups[0]===groups[1]")
    assert page.evaluate("usageProgress.steps[0].request_phases.includes('connecting')")
    assert page.evaluate("!usageProgress.steps[1].request_phases.includes('connecting')")
    assert page.evaluate("calls.length===2")
    page.evaluate("finishCloud()")
    page.wait_for_function("!busy && selectedRun?.status === 'completed'")
    assert page.evaluate("selectedRun.steps.slice(0,2).map(s=>s.parallel_with)") == ["s2","s1"]
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.close()
    print("PASS parallel Workbench dispatch and per-model progress")


def check_short_review_cutoff(browser, host):
    page = browser.new_page()
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(host + "/") else route.abort())
    page.add_init_script("(" + FIXTURE + ")();" + """
      const relay = window.fetch;
      window.fetch = (url, options) => {
        if (url === "/api/relay" && options?.method === "POST") {
          const request = JSON.parse(options.body);
          if (request.stage === "assess" && request.model === "second:latest") {
            calls.push(request);
            return Promise.resolve(new Response(JSON.stringify({model:request.model,stop_reason:"output-limit",
              input_tokens:15,output_tokens:32,text:"Discarded review"})));
          }
        }
        return relay(url,options);
      };
    """)
    page.goto(host + "/workbench.html")
    page.wait_for_function("typeof runtimeInfo !== 'undefined' && runtimeInfo.runtime === 'local'")
    page.evaluate("""() => {
      runtimeInfo.local_models=['first:latest','second:latest'];
      installLocalTaskModels(runtimeInfo.local_models);
      for (const model of taskModels("adaptive")) routingPool[model.id]={enabled:false};
      for (const model of runtimeInfo.local_models) routingPool['ollama:'+model]={enabled:true};
      pickComposerRoute(null);
    }""")
    page.locator("#goal").fill("Give a short answer.")
    page.locator("#run-button").click()
    page.wait_for_function("!busy && selectedRun?.status === 'completed'")
    assert page.evaluate("calls.map(c=>c.stage+':'+c.model)") == [
        "solve:first:latest", "assess:second:latest", "assess:first:latest"]
    assert page.evaluate("calls[1].prompt===calls[2].prompt && selectedRun.result==='First answer'")
    assert page.evaluate("selectedRun.steps[2].check_method==='Same model assessment'")
    assert page.evaluate("selectedRun.steps[2].route.previousOutcome==='output-limit'")
    assert "Discarded review" not in page.evaluate("JSON.stringify(selectedRun)")
    page.close()
    print("PASS short Smart preserves the answer and switches only the reviewer")


if __name__ == "__main__":
    web = Path(__file__).resolve().parents[1] / "web"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=web)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.getenv("HALO_TEST_CHROMIUM"))
            for viewport in (320, 390, 1440):
                check(browser, f"http://127.0.0.1:{server.server_port}", viewport)
            check_assignment_evidence(browser, f"http://127.0.0.1:{server.server_port}")
            check_assignment_evidence(browser, f"http://127.0.0.1:{server.server_port}", cutoff=True)
            check_specialties(browser, f"http://127.0.0.1:{server.server_port}")
            check_gguf_cutoff(browser, f"http://127.0.0.1:{server.server_port}")
            check_magnitude(browser, f"http://127.0.0.1:{server.server_port}")
            check_ram_engine(browser, f"http://127.0.0.1:{server.server_port}")
            check_parallel(browser, f"http://127.0.0.1:{server.server_port}")
            check_short_review_cutoff(browser, f"http://127.0.0.1:{server.server_port}")
            browser.close()
        server.shutdown()
