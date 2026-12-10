/* Workbench integration; globals belong to the existing app.js catalog and form. */
function readTaskStorage(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) || fallback; } catch { return fallback; }
}
function storeTaskSettings() {
  try { localStorage.setItem(POOL_KEY, JSON.stringify(routingPool)); } catch { /* optional storage */ }
}
function restoreCustomTaskModels() {
  const saved = readTaskStorage(CUSTOM_MODELS_KEY, []);
  if (!Array.isArray(saved)) return;
  for (const item of saved.slice(0,30)) {
    if (item && Object.hasOwn(PROVIDERS,item.provider) && item.provider !== "ollama"
        && HaloCatalogue.validModelId(item.provider,item.model)) addTaskModel(item.provider,item.model,false);
  }
}
function addTaskModel(provider,model,persist=true) {
  const id=provider+":"+model;
  const existing = MODELS.findIndex(m=>m.id===id);
  const custom = {id,provider,model,label:model,
    group:"Custom API models",sub:"Custom model identifier; availability depends on your provider account.",
    tag:"Custom",isCloud:true,rates:null,slots:["primary","cloud"],custom:true,exactModel:true};
  if (existing < 0) MODELS.push(custom);
  else if (MODELS[existing].discovered) MODELS[existing] = custom;
  if(persist) {
    try { localStorage.setItem(CUSTOM_MODELS_KEY,JSON.stringify(MODELS.filter(m=>m.custom).map(m=>({provider:m.provider,model:m.model})))); }
    catch { /* optional storage */ }
  }
  return id;
}
const DEFAULT_LOCAL_CONTEXT = 4096;
const MAX_LOCAL_CONTEXT = 32768;
function modelRunLimits(model, cfg) {
  const whole = (value,min,max) => {
    const n = Number(value);
    return Number.isSafeInteger(n) && n>=min && n<=max ? n : null;
  };
  const local=model.provider==="ollama" && !model.isCloud;
  const catalogue = !local && typeof modelCatalogue !== "undefined" && modelCatalogue.current().status==="fresh"
    ? catalogueMetadata(model) : null;
  const automaticContext=local ? DEFAULT_LOCAL_CONTEXT : whole(catalogue?.contextTokens,512,2000000);
  const manualContext=whole(cfg.context,local?1024:512,local?MAX_LOCAL_CONTEXT:2000000);
  const publishedOutput=whole(catalogue?.maxOutputTokens,32,2000000);
  const manualOutput=whole(cfg.reply,32,4096);
  return {
    contextTokens:manualContext!==null ? Math.min(manualContext, !local && automaticContext!==null ? automaticContext : Infinity) : automaticContext,
    maxOutputTokens:manualOutput!==null ? Math.min(manualOutput,publishedOutput ?? Infinity) : publishedOutput,
  };
}
function taskModels(policy=form.elements.policy.value, pinnedId=selectedSlots.primary) {
  return MODELS.filter(m => {
    if(policy==="local")return m.id===pinnedId;
    if(policy==="strong")return m.id===selectedSlots.cloud;
    return routingPool[m.id]?.enabled ?? [selectedSlots.primary,selectedSlots.cloud].includes(m.id);
  }).map(m => {
    const cfg=routingPool[m.id]||{};
    const rate = (key,fallback) => cfg[key] === "" ? null : cfg[key] === undefined ? fallback : Number(cfg[key]);
    const input=rate("input",m.rates?.in ?? null), output=rate("output",m.rates?.out ?? null);
    const model=m.provider==="ollama" && m.model==="auto" ? runtimeInfo.local_model || "auto" : m.model;
    const verifiedVersion = m.provider === 'ollama' && runtimeInfo.runtime === 'local'
      ? HaloRoutingPreferences.ollamaVersion(runtimeInfo.local_model_versions?.[model]) : null;
    return {...m,model,verifiedVersion,learningIdentity:verifiedVersion?"ollama:"+model:null,exactModel:true,connected:isModelReady(m),
      directProviderChoice:cfg.direct===true,
      adapterEfforts:HaloRoutingPreferences.adapterEfforts(m.provider, model),
      rates:input!==null && output!==null ? {in:input,out:output} : null,
      freeConfirmed:cfg.free===true,...modelRunLimits(m,cfg)};
  });
}
function taskCloudActive(policy) {
  return taskModels(policy).some(m=>m.connected && m.isCloud);
}
function renderRoutingPool() {
  const root=document.querySelector("#routing-pool");
  if(!root)return;
  root.replaceChildren();
  for(const model of MODELS) {
    if (model.discovered && !Object.hasOwn(routingPool, model.id) &&
        !Object.values(selectedSlots).includes(model.id)) continue;
    const cfg=routingPool[model.id]||{};
    const row=element("details","pool-model");
    const head=element("summary");
    const label=element("label","pool-toggle");
    const enabled=element("input");
    enabled.type="checkbox";
    const ready = isModelReady(model);
    enabled.disabled = !ready;
    enabled.checked = ready && (cfg.enabled ?? Object.values(selectedSlots).includes(model.id));
    enabled.addEventListener("click",e=>e.stopPropagation());
    enabled.addEventListener("change",()=>{
      routingPool[model.id]={...(routingPool[model.id]||{}),enabled:enabled.checked};storeTaskSettings();renderConfiguredTriggers();syncForm();
    });
    label.addEventListener("click",e=>e.stopPropagation());
    label.append(enabled,element("span","",model.label));
    head.append(label, element("span", "field-note", ready ? "Ready" :
      model.provider === "ollama" ? "Not installed" : "Connect provider"));
    row.append(head);
    const fields=element("div","pool-fields");
    fields.append(element("p","field-note",model.provider+" · "+model.model));
    const inputs = [
      ["context", "Context window (tokens)", model.isCloud ? 512 : 1024, model.isCloud ? 2000000 : MAX_LOCAL_CONTEXT, 1, undefined],
      ["reply", "Maximum reply (tokens)", 32, 4096, 1, undefined],
    ];
    if (model.isCloud) inputs.push(["input","Input $ / 1M",0,100000,.001,model.rates?.in],
      ["output","Output $ / 1M",0,100000,.001,model.rates?.out]);
    for(const [key,title,min,max,step,base] of inputs) {
      const wrapper=element("label","pool-field",title);
      const input=element("input");input.type="number";input.min=min;input.max=max;input.step=step;
      input.placeholder=["context","reply"].includes(key)?"Automatic":"Unknown";
      input.value=cfg[key] ?? base ?? "";
      input.addEventListener("change",()=>{
        if(!input.checkValidity()){input.reportValidity();return;}
        routingPool[model.id]={...(routingPool[model.id]||{}),[key]:input.value};storeTaskSettings();
      });
      wrapper.append(input);fields.append(wrapper);
    }
    if(model.isCloud) {
      const free=element("label","pool-toggle");
      const check=element("input");check.type="checkbox";check.checked=cfg.free===true;
      check.addEventListener("change",()=>{
        routingPool[model.id]={...(routingPool[model.id]||{}),free:check.checked};storeTaskSettings();
      });
      free.append(check,element("span","","My account provides this model free (quota still applies)"));
      fields.append(free);
    } else fields.append(element("p","field-note","Runs on your device. Larger context settings may need more memory and run more slowly."));
    row.append(fields);root.append(row);
  }
}
function installLocalTaskModels(names) {
  if(!Array.isArray(names))return;
  for (let index = MODELS.length - 1; index >= 0; index--) {
    if (MODELS[index].provider === "ollama" && MODELS[index].model !== "auto") MODELS.splice(index, 1);
  }
  for(const model of names.slice(0,40)) {
    if(!/^[a-zA-Z0-9._:/-]{1,120}$/.test(model))continue;
    if(!MODELS.some(m=>m.id==="ollama:"+model))MODELS.push({
      id:"ollama:"+model,provider:"ollama",model,label:model,sub:"Installed Ollama model on this computer.",
      tag:"Local",isCloud:false,rates:null,slots:["primary","cloud"]
    });
  }
}
async function refreshInstalledTaskModels() {
  const response = await fetch("/api/models", { cache: "no-store", signal: AbortSignal.timeout(6500) });
  if (!response.ok) throw new Error("Couldn’t refresh installed models.");
  const data = await response.json();
  runtimeInfo.local_model = data.local_model || "";
  runtimeInfo.local_models = data.local_models || [];
  runtimeInfo.local_model_versions = data.local_model_versions || {};
  installLocalTaskModels(runtimeInfo.local_models);
  renderRoutingPool();
  renderSlotControls();
  syncForm();
  return runtimeInfo.local_models;
}
function renderTaskDetails(run, target) {
  const section=element("section","task-progress");
  section.append(element("h3","","Task steps"));
  const list=element("ol","task-plan");
  for(const step of run.plan||[]) {
    const output=run.partial_results?.find(r=>r.id===step.id);
    const item=element("li");
    item.append(element("strong","",step.title),element("span","field-note",
      output?.assessed?"Model assessed":output?"Draft · awaiting assessment":run.status==="running"?"Pending":"Incomplete"),
      element("p","",step.instruction));
    item.append(element("p","field-note","Estimated effort: "+(step.effort||"unknown")+" · planning estimate"));
    if(step.depends_on?.length)item.append(element("p","field-note","Uses: "+step.depends_on.join(", ")));
    list.append(item);
  }
  section.append(list);
  if(run.error)section.append(element("p","step-error",run.error));
  if(run.status==="partial")for(const partial of run.partial_results||[]) {
    const details=element("details");
    details.append(element("summary","","Partial output · "+partial.title+(partial.assessed?" (model assessed)":" (unassessed)")),element("pre","",partial.answer));section.append(details);
  }
  section.append(element("p","field-note","Effort estimates are planning hints. Tokens and latency are measured after each call; no exact computation or factual correctness is inferred."));
  target.append(section);
}
function initTaskControls() {
  document.querySelector("#settings-open").addEventListener("click",renderRoutingPool);
  document.querySelector("#add-custom-model").addEventListener("click",()=>{
    const provider=document.querySelector("#custom-provider").value, model=document.querySelector("#custom-model").value.trim();
    const status=document.querySelector("#custom-model-status");
    if(!HaloCatalogue.validModelId(provider,model)){status.textContent="Enter a valid API model identifier.";return;}
    if (!isProviderUnlocked(provider)) {
      status.textContent = "Connect the provider first.";
      return;
    }
    const id=addTaskModel(provider,model);
    routingPool[id]={...(routingPool[id]||{}),enabled:true};storeTaskSettings();renderSlotControls();syncForm();
    status.textContent="Added. Connect the provider and set prices or confirm your account's free tier.";
  });
  document.querySelector("#refresh-models").addEventListener("click",async()=>{
    if(runtimeInfo.runtime!=="local"){showNotice("Installed models are available in HALO Desktop or the local server.");return;}
    try {
      const models = await refreshInstalledTaskModels();
      showNotice(models.length ? "Installed model list refreshed." : "No installed Ollama models found. Start Ollama and install a model.");
    }catch(err){showNotice(err.message);}
  });
}


/* Attachment and analysis state stay in this tab. No run history, model learning, or server record. */
const documentLimit = 24576;
let workbenchDocument = null;
let workbenchDocumentVersion = 0;
const documentUI = id => window.document.getElementById(id);

function clearWorkbenchDocument() {
  workbenchDocumentVersion++;
  workbenchDocument = null;
  documentUI("attach-document-file").value = "";
  documentUI("document-options").hidden = true;
  documentUI("document-result").hidden = true;
  documentUI("document-result").replaceChildren();
  documentUI("document-send-consent").checked = false;
  form.elements.goal.required = true;
  form.elements.goal.setCustomValidity("");
}

function documentModels() {
  return [...new Map(["local", "strong", "adaptive"].flatMap(policy => taskModels(policy))
    .filter(model => model.connected && !["auto", "openrouter/free", "openrouter/auto"].includes(model.model)
      && !(model.provider === "ollama" && /[:/-]cloud(?:$|[:/-])/i.test(model.model)))
    .map(model => [model.id, model])).values()];
}

function updateDocumentMode() {
  const source = documentUI("document-source-mode").checked;
  documentUI("document-model-options").hidden = source;
  documentUI("document-mode-note").textContent = source
    ? "Find relevant quotes and line references without sending the file to a model. No web or earlier chat context."
    : "Sends one document request to the selected model only, without fallback. The analysis is not saved in HALO history.";
  form.elements.goal.required = !source;
  form.elements.goal.setCustomValidity("");
  const select = documentUI("document-model");
  const current = select.value;
  const models = documentModels();
  select.replaceChildren(element("option", "", "Choose a connected model"));
  select.options[0].value = "";
  for (const entry of models) {
    const option = element("option", "", entry.label + " · " + (PROVIDERS[entry.provider]?.name || entry.provider));
    option.value = entry.id;
    option.disabled = strictZeroCostControl.checked && !allowsStrictModel(entry);
    select.append(option);
  }
  if (models.some(model => model.id === current)) select.value = current;
  updateDocumentConsent();
}

function updateDocumentConsent() {
  const id = documentUI("document-model").value;
  const model = documentModels().find(entry => entry.id === id);
  const wrapper = documentUI("document-cloud-confirm");
  wrapper.hidden = !model?.isCloud;
  documentUI("document-send-consent").checked = false;
  if (model?.isCloud) wrapper.querySelector("span").textContent =
    `I agree to send the attachment and my request through HALO to ${PROVIDERS[model.provider]?.name || model.provider} for this analysis.`;
}

function initWorkbenchDocuments() {
  const input = documentUI("attach-document-file");
  documentUI("attach-document").addEventListener("click", () => {
    if (pendingPromptEdit) {
      showNotice("Send or cancel the edited message before attaching a document.");
      return;
    }
    if (!busy) input.click();
  });
  input.addEventListener("change", async () => {
    const file = input.files?.[0];
    if (!file) return;
    if (pendingPromptEdit) {
      input.value = "";
      showNotice("Send or cancel the edited message before attaching a document.");
      return;
    }
    clearWorkbenchDocument();
    const version = workbenchDocumentVersion;
    try {
      if (!/\.(?:txt|md)$/i.test(file.name) || !file.size || file.size > documentLimit)
        throw new Error("Choose a nonempty .txt or .md file up to 24 KB. PDFs and Word files aren’t supported yet.");
      let contents;
      try { contents = new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()); }
      catch { throw new Error("This file is not readable UTF-8 text."); }
      if (!contents.trim() || /[\u0000-\u0008\u000b\u000c\u000e-\u001f]/u.test(contents))
        throw new Error("Choose a readable plain-text or Markdown file.");
      if (version !== workbenchDocumentVersion) return;
      workbenchDocument = { name: file.name, contents };
      documentUI("attached-document-name").textContent = file.name;
      documentUI("document-source-mode").checked = true;
      documentUI("document-model").replaceChildren();
      documentUI("document-options").hidden = false;
      documentUI("composer-tools").open = false;
      updateDocumentMode();
      documentUI("document-source-mode").focus();
      showNotice();
    } catch (error) {
      if (version === workbenchDocumentVersion) showNotice(error.message);
    }
  });
  documentUI("remove-document").addEventListener("click", () => {
    clearWorkbenchDocument();
    form.elements.goal.focus();
  });
  for (const id of ["document-source-mode", "document-analysis-mode"])
    documentUI(id).addEventListener("change", updateDocumentMode);
  documentUI("document-model").addEventListener("change", updateDocumentConsent);
}

async function runWorkbenchDocument() {
  const attachment = workbenchDocument;
  if (!attachment) return;
  const version = workbenchDocumentVersion;
  const goal = form.elements.goal.value.trim();
  const region = documentUI("document-result");
  const source = documentUI("document-source-mode").checked;
  showNotice();
  if (source) {
    const result = HaloDocumentHarness.extractDocumentNotes({ query: goal, document: attachment.contents });
    region.replaceChildren(element("h3", "", "Source mode · document notes"));
    if (result.state !== "completed") {
      region.append(element("p", "", "Insufficient evidence. The document has no line containing all the requested terms."));
    } else {
      region.append(element("p", "field-note", "Verbatim excerpts, not inferred answers."));
      for (const { line, quote, clipped } of result.excerpts) {
        region.append(element("cite", "", `${attachment.name} · line ${line}${clipped ? " (excerpt)" : ""}`),
          element("blockquote", "", quote));
      }
    }
    region.hidden = false;
    region.scrollIntoView({ block: "nearest" });
    return;
  }

  const entry = documentModels().find(model => model.id === documentUI("document-model").value);
  const strict = strictZeroCostControl.checked;
  if (!entry || (strict && !allowsStrictModel(entry))) {
    showNotice("Select a connected model allowed by your current settings. No document was sent.");
    return;
  }
  const prefs = routingPrefs.get();
  const blocked = HaloRoutingPreferences.routeBlock(entry, prefs, 0);
  if (blocked) { showNotice(blocked); return; }
  if (entry.isCloud && !documentUI("document-send-consent").checked) {
    documentUI("document-send-consent").focus();
    showNotice("Confirm sending the document to the selected cloud provider first.");
    return;
  }
  documentUI("document-send-consent").checked = false;
  busy = true;
  runButton.disabled = true;
  runButton.setAttribute("aria-busy", "true");
  region.replaceChildren(element("h3", "", "Analyzing document"), element("p", "", "Using " + entry.label + " only."));
  region.hidden = false;
  try {
    const cost = documentUI("cost-limit");
    const analysis = await HaloTasks.analyzeDocument({
      entry, goal, document: attachment.contents, budget: form.elements.budget.valueAsNumber,
      costLimit: cost.value === "" ? null : cost.valueAsNumber,
      call: (model, prompt, limit, localContext) => callModelStage(model, prompt, "solve",
        { localContext }, limit, strict, false, prefs.effort, undefined, true),
    });
    if (version !== workbenchDocumentVersion) return;
    const analysisBody = element("div", "assistant-content");
    region.replaceChildren(element("h3", "", "Document analysis"),
      element("p", "field-note", "This analysis may be incomplete or incorrect."),
      analysisBody);
    renderAssistantMarkdown(analysisBody, analysis);
  } catch (error) {
    if (version !== workbenchDocumentVersion) return;
    region.replaceChildren(element("h3", "", "Document analysis stopped"),
      element("p", "", error.message || "The selected model couldn’t complete this request. No fallback was used."));
  } finally {
    busy = false;
    runButton.disabled = false;
    runButton.removeAttribute("aria-busy");
    renderChatSidebar();
  }
  if (version === workbenchDocumentVersion) region.scrollIntoView({ block: "nearest" });
}
