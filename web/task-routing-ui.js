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
    if (item && Object.hasOwn(PROVIDERS,item.provider) && !["sim","ollama"].includes(item.provider)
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
    return {...m,model,exactModel:true,connected:isProviderUnlocked(m.provider),
      rates:input!==null && output!==null ? {in:input,out:output} : null,
      freeConfirmed:cfg.free===true,contextTokens:Number(cfg.context)||null};
  });
}
function taskCloudActive(primary,fallback,policy) {
  return form.elements.workflow.value==="general"
    ? taskModels(policy).some(m=>m.connected && m.isCloud && m.provider!=="sim")
    : RelayCloudUsage.cloudActive(primary,fallback,policy);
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
    enabled.checked=cfg.enabled ?? [selectedSlots.primary,selectedSlots.cloud].includes(model.id);
    enabled.addEventListener("click",e=>e.stopPropagation());
    enabled.addEventListener("change",()=>{
      routingPool[model.id]={...(routingPool[model.id]||{}),enabled:enabled.checked};storeTaskSettings();syncForm();
    });
    label.addEventListener("click",e=>e.stopPropagation());
    label.append(enabled,element("span","",model.label));
    head.append(label,element("span","field-note",isProviderUnlocked(model.provider)?"Connected":"Not connected"));
    row.append(head);
    const fields=element("div","pool-fields");
    fields.append(element("p","field-note",model.provider+" · "+model.model));
    if(model.isCloud && model.provider!=="sim") {
      for(const [key,title,base] of [["input","Input $ / 1M",model.rates?.in],["output","Output $ / 1M",model.rates?.out],["context","Context tokens",undefined]]) {
        const wrapper=element("label","pool-field",title);
        const input=element("input");input.type="number";input.min=key==="context"?"512":"0";
        input.max=key==="context"?"1000000":"100000";input.step=key==="context"?"1":"0.001";
        input.placeholder=key==="context"?"Provider limit":"Unknown";
        input.value=cfg[key] ?? base ?? "";
        input.addEventListener("change",()=>{
          if(!input.checkValidity()){input.reportValidity();return;}
          routingPool[model.id]={...(routingPool[model.id]||{}),[key]:input.value};storeTaskSettings();
        });
        wrapper.append(input);fields.append(wrapper);
      }
      const free=element("label","pool-toggle");
      const check=element("input");check.type="checkbox";check.checked=cfg.free===true;
      check.addEventListener("change",()=>{
        routingPool[model.id]={...(routingPool[model.id]||{}),free:check.checked};storeTaskSettings();
      });
      free.append(check,element("span","","My account provides this model free (quota still applies)"));
      fields.append(free);
    } else fields.append(element("p","field-note",model.provider==="sim"?"Routing demonstration only; cannot answer real questions.":"Runs on your device. No API charge; hardware use and latency still count."));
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
function renderTaskDetails(run) {
  const section=element("section","task-progress");
  section.append(element("h3","","Task steps"));
  const list=element("ol","task-plan");
  for(const step of run.plan||[]) {
    const output=run.partial_results?.find(r=>r.id===step.id);
    const item=element("li");
    item.append(element("strong","",step.title),element("span","field-note",
      output?.assessed?(run.mode==="demo"?"Simulated check":"Model assessed"):output?"Draft · awaiting assessment":run.status==="running"?"Pending":"Incomplete"),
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
  trace.append(section);
}
function initTaskControls() {
  document.querySelector("#settings-open").addEventListener("click",renderRoutingPool);
  document.querySelector("#workflow").addEventListener("change",()=>{syncForm();savePreferences();});
  document.querySelector("#add-custom-model").addEventListener("click",()=>{
    const provider=document.querySelector("#custom-provider").value, model=document.querySelector("#custom-model").value.trim();
    const status=document.querySelector("#custom-model-status");
    if(!HaloCatalogue.validModelId(provider,model)){status.textContent="Enter a valid API model identifier.";return;}
    const id=addTaskModel(provider,model);
    routingPool[id]={...(routingPool[id]||{}),enabled:true};storeTaskSettings();renderRoutingPool();
    status.textContent="Added. Connect the provider and set prices or confirm your account's free tier.";
  });
  document.querySelector("#refresh-models").addEventListener("click",async()=>{
    if(runtimeInfo.runtime!=="local"){showNotice("Installed models are available in HALO Desktop or the local server.");return;}
    try {
      const r=await fetch("/api/models");if(!r.ok)throw new Error("Local model discovery failed.");
      const data=await r.json();runtimeInfo.local_model=data.local_model||"";
      installLocalTaskModels(data.local_models);renderRoutingPool();renderSlotControls();syncForm();
      showNotice(data.local_models?.length?"Installed model list refreshed.":"No installed Ollama models found. Start Ollama and install a model.");
    }catch(err){showNotice(err.message);}
  });
}

