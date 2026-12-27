/* Shared policy filters and opt-in, local-only routing evidence. */
(() => {
  "use strict";
  const KEY = "halo.routing-preferences.v1";
  const SAMPLES = KEY + ".samples";
  const MODALITIES = ["text", "image", "audio", "video"];
  const EFFORTS = ["default", "minimal", "low", "medium", "high", "xhigh", "max"];
  const GROQ_EFFORTS = ["low", "medium", "high"];
  const GROQ_MODELS = ["openai/gpt-oss-20b", "openai/gpt-oss-120b"];
  const adapterEfforts = (provider, model) =>
    provider === "groq" && GROQ_MODELS.includes(model) ? [...GROQ_EFFORTS] : [];
  const STAGES = ["plan", "solve", "assess", "synthesize"];
  const SKILLS = ["extraction", "calculation", "coding", "writing", "analysis", "general"];
  const POLICIES = ["adaptive", "local", "strong"];
  const COMPLEXITIES = ["direct", "planned"];
  const MIN_SAMPLES = 5;
  const MAX_SAMPLES = 160;
  const MAX_CLOUD_ATTEMPTS = 36;
  const allowedNumber = value => Number.isInteger(value) && value >= 0 && value <= MAX_CLOUD_ATTEMPTS;
  const clean = raw => ({
    privacy: raw?.privacy === "local-only" ? "local-only" : "hybrid",
    modality: MODALITIES.includes(raw?.modality) ? raw.modality : "text",
    cloudAttemptLimit: allowedNumber(raw?.cloudAttemptLimit) ? raw.cloudAttemptLimit : null,
    effort: GROQ_EFFORTS.includes(raw?.effort) ? raw.effort : "default",
    learn: raw?.learn === true,
  });

  // Adapter capabilities are explicit, never inferred from catalogue model tags.
  // A model accepting an image does not prove this Workbench adapter can send it.
  function routeBlock(entry, raw, cloudAttempts = 0) {
    const prefs = clean(raw);
    if (entry.isCloud !== false && prefs.privacy === "local-only") return "Privacy is set to local-only.";
    if (prefs.modality !== "text" && !entry.adapterModalities?.includes(prefs.modality)) {
      return "Support for " + prefs.modality + " is not explicitly known for this route.";
    }
    if (prefs.effort !== "default" && !entry.adapterEfforts?.includes(prefs.effort)) {
      return "This route cannot request the specified reasoning effort.";
    }
    if (entry.isCloud !== false && prefs.cloudAttemptLimit !== null && cloudAttempts >= prefs.cloudAttemptLimit) {
      return "The cloud attempt limit was reached (including retries).";
    }
    return null;
  }

  const identifier = value => typeof value === "string" && value.length > 0 && value.length <= 160;
  function recordShape(sample) {
    if (!sample || sample.mode !== "live" || sample.workflow !== "general" ||
        !STAGES.includes(sample.stage) || !POLICIES.includes(sample.policy) ||
        !COMPLEXITIES.includes(sample.complexity) || !EFFORTS.includes(sample.effort) ||
        !MODALITIES.includes(sample.modality) || !["ok", "failed", "rejected"].includes(sample.status) ||
        !identifier(sample.runId) || !identifier(sample.version) || !identifier(sample.modelId) ||
        !Number.isFinite(sample.latency) || sample.latency < 0 || sample.latency > 3_600_000) return null;
    if (sample.skill !== undefined && (sample.stage !== "solve" || sample.complexity !== "planned" ||
        !SKILLS.includes(sample.skill))) return null;
    // Older reviewer records conflate valid critiques with malformed replies.
    if (sample.stage === "assess" && sample.reviewFormat !== 2) return null;
    const {mode, workflow, stage, policy, complexity, effort, modality, status, runId, version, modelId, latency} = sample;
    return {mode, workflow, stage, policy, complexity, effort, modality, status, runId, version, modelId, latency,
      ...(sample.skill ? {skill:sample.skill} : {}), ...(stage==="assess" ? {reviewFormat:2} : {})};
  }

  function summarize(entry, context, samples, prefs) {
    if (!clean(prefs).learn || !identifier(entry.verifiedVersion)) return null;
    const seen = new Set();
    const evidence = [];
    for (const raw of samples) {
      const row = recordShape(raw);
      if (!row || row.version !== entry.verifiedVersion || row.modelId !== (entry.learningIdentity || entry.id) ||
          ["stage", "skill", "policy", "complexity", "effort", "modality"].some(key => row[key] !== context[key]) ||
          seen.has(row.runId)) continue;
      seen.add(row.runId);
      evidence.push(row);
    }
    if (evidence.length < MIN_SAMPLES) return null;
    const latencies = evidence.map(row => row.latency).sort((a,b)=>a-b);
    const middle = Math.floor(latencies.length/2);
    const medianMs = latencies.length % 2 ? latencies[middle] : (latencies[middle-1]+latencies[middle])/2;
    return { samples:evidence.length, passed:evidence.filter(row=>row.status==="ok").length, medianMs };
  }

  function rankWithHistory(ordered, context, samples, prefs, priceOf) {
    const rows = ordered.map(entry => {
      const stat = summarize(entry, context, samples, prefs);
      return {entry, stat, reason: stat
        ? "Comparable history" + (context.skill ? " (" + context.skill + ")" : "") + ": " + stat.passed + "/" + stat.samples + " successful stages, " +
          Math.round(stat.medianMs) + " ms median across outcomes (not a quality benchmark)."
        : ""};
    });
    if (context.policy !== "adaptive" || !clean(prefs).learn) return rows;
    // History only changes the order of explicitly priced peers in the same
    // local/cloud tier. Unknown-cost or unmeasured models stay in their slots.
    for (let i = 0; i < rows.length;) {
      const price = priceOf(rows[i].entry);
      const cloud = rows[i].entry.isCloud;
      let j = i+1;
      while(j < rows.length && Number.isFinite(price) && priceOf(rows[j].entry) === price && rows[j].entry.isCloud === cloud) ++j;
      const slots = [];
      for (let k = i; k < j; ++k) if (rows[k].stat) slots.push(k);
      const ranked = slots.map(k=>rows[k]).sort((a,b) =>
        b.stat.passed/b.stat.samples-a.stat.passed/a.stat.samples || a.stat.medianMs-b.stat.medianMs);
      slots.forEach((slot,k)=>{ rows[slot]=ranked[k]; });
      i = j;
    }
    return rows;
  }

  const ollamaVersion = value => typeof value === "string" && /^sha256:[a-f0-9]{64}$/.test(value) ? value : null;
  const solveSkill = (run, step) => run.complexity==="planned" && step.stage==="solve" ? step.skill : undefined;
  // A validated critique rejected the answer, not the reviewer's output.
  const succeeded = step => step.status==="ok" || (step.stage==="assess" &&
    step.status==="rejected" && step.assessment?.passed===false);
  function observations(run, prefs) {
    if (!prefs.learn || run.mode !== "live" || run.workflow !== "general" || run.status === "running") return [];
    const groups = new Map();
    for (const step of run.steps || []) {
      if (step.provider !== "ollama" || step.tier !== "local" || step.status === "skipped") continue;
      const skill = solveSkill(run, step);
      if (skill !== undefined && !SKILLS.includes(skill)) continue;
      const key = JSON.stringify([step.requested_model || step.model,step.stage,skill]);
      const rows = groups.get(key) || [];
      rows.push(step); groups.set(key,rows);
    }
    return [...groups.values()].flatMap(steps => {
      const first = steps[0], version = ollamaVersion(first.model_version);
      if (!version || steps.some(step => step.model_version !== version || step.model !== first.model ||
        !["ok","rejected","failed"].includes(step.status) || !Number.isFinite(step.verified_inference_ms) || step.verified_inference_ms < 0)) return [];
      return [{mode:"live",workflow:"general",runId:run.id,stage:first.stage,policy:run.policy,complexity:run.complexity,
        ...(solveSkill(run, first) ? {skill:first.skill} : {}),
        ...(first.stage==="assess" ? {reviewFormat:2} : {}),
        modelId:"ollama:"+first.model,version,effort:prefs.effort,modality:prefs.modality,
        status:steps.every(succeeded)?"ok":"rejected",
        latency:steps.reduce((sum,step)=>sum+step.verified_inference_ms,0)}];
    });
  }

  function create(storage) {
    let prefs = clean();
    let samples = [];
    try {
      prefs = clean(JSON.parse(storage?.getItem(KEY) || "{}"));
      const raw = prefs.learn && storage?.getItem(SAMPLES);
      const existing = raw && raw.length < 80_000 ? JSON.parse(raw) : [];
      if (Array.isArray(existing)) samples = existing.slice(-MAX_SAMPLES).map(recordShape).filter(Boolean);
    } catch { /* The current session does not need persistent storage. */ }
    const persist = () => { try { storage?.setItem(SAMPLES,JSON.stringify(samples)); } catch {} };
    function reset() {
      samples = [];
      try { storage?.removeItem(SAMPLES); } catch {}
    }
    function save(raw) {
      prefs = clean(raw);
      try { storage?.setItem(KEY,JSON.stringify(prefs)); } catch {}
      if (!prefs.learn) reset();
      return {...prefs};
    }
    function record(raw) {
      if (!prefs.learn) return;
      const sample = recordShape(raw);
      if (!sample) return;
      samples = samples.filter(row => !["runId","stage","skill","modelId","version","policy","complexity","effort","modality"]
        .every(key=>row[key]===sample[key]));
      samples.push(sample);
      samples = samples.slice(-MAX_SAMPLES);
      persist();
    }
    return {get:()=>({...prefs}), save, record, reset, samples:()=>samples.map(row=>({...row}))};
  }

  function mount(container, store) {
    if (!container) return;
    const doc = container.ownerDocument;
    function el(tag, text) { const node = doc.createElement(tag); if (text) node.textContent=text; return node; }
    const prefs = store.get();
    const privacy = el("select");
    for (const [key, label] of [["hybrid","Allow local and cloud models"],["local-only","Local only (no cloud attempts)"]]) {
      const option=el("option",label);option.value=key;privacy.append(option);
    }
    privacy.value=prefs.privacy;
    const count=el("input");count.type="number";count.min="0";count.max=String(MAX_CLOUD_ATTEMPTS);count.step="1";
    count.placeholder="Use workflow limit";count.value=prefs.cloudAttemptLimit ?? "";
    const effort=el("select");
    for (const [value,label] of [["default","Default (no override)"],["low","Low"],["medium","Medium"],["high","High"]]) {
      const option=el("option",label);option.value=value;effort.append(option);
    }
    effort.value=prefs.effort;
    const effortNote=el("p","Low, Medium and High limit this run to GPT-OSS 20B or 120B on Groq. Default keeps your usual model choices. More effort can use more tokens and take longer.");
    effortNote.className="field-note";
    const learn=el("input");learn.type="checkbox";learn.checked=prefs.learn;
    const clear=el("button","Reset learned evidence");clear.type="button";clear.className="text-button";
    const feedback=el("p");feedback.className="field-note";feedback.setAttribute("role","status");
    const hint=el("p","The current Workbench routes text only. The cloud attempt limit includes retries, planning and assessments. An empty limit keeps the existing workflow cap.");
    hint.className="field-note";
    const learningNote=el("p","Learning is off by default. If enabled, HALO keeps stage outcomes, timing and planned task types on this device by model version. Learning saves no prompts and makes no extra model calls. Only Ollama models with a verified digest are currently learnable; cloud models and synthetic runs are excluded. Turning learning off clears its evidence.");
    learningNote.className="field-note";
    function field(title, control) { const label=el("label",title+" ");label.className="field";label.append(control);return label; }
    container.replaceChildren(field("Privacy",privacy),field("Cloud attempts per run",count),hint,
      field("Reasoning effort",effort),effortNote,
      field("Use comparable past runs",learn),learningNote,clear,feedback);
    function save() {
      const validCount=count.checkValidity();
      store.save({...store.get(),privacy:privacy.value,
        cloudAttemptLimit:validCount?(count.value===""?null:count.valueAsNumber):0,effort:effort.value,learn:learn.checked});
      feedback.textContent=validCount ? "Routing preferences saved on this device."
        : "Cloud routing is paused. Enter a whole cloud attempt limit from 0 to "+MAX_CLOUD_ATTEMPTS+".";
    }
    for (const input of [privacy,count,effort,learn]) input.addEventListener("change",save);
    clear.addEventListener("click",()=>{store.reset();feedback.textContent="Learned evidence cleared.";});
  }

  const api = { clean, adapterEfforts, ollamaVersion, observations, routeBlock, summarize, rankWithHistory, create, mount };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else globalThis.HaloRoutingPreferences = api;
})();
