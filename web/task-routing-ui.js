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
function taskModels(policy=form.elements.policy.value) {
  return MODELS.filter(m => {
    if(policy==="local")return m.id===selectedSlots.primary;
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

