"use strict";

const form = document.querySelector("#task-form");
const trace = document.querySelector("#trace");
const traceState = document.querySelector("#trace-state");
const notice = document.querySelector("#notice");
const providerDialog = document.querySelector("#providers");
const runButton = document.querySelector("#run-button");
const compareButton = document.querySelector("#compare-button");
const benchmarkButton = document.querySelector("#benchmark-button");
const example = { goal: form.elements.goal.value, notes: form.elements.notes.value };
const integer = new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 });
const currency = new Intl.NumberFormat(undefined, {
  style: "currency", currency: "USD", maximumFractionDigits: 6
});
const policies = {
  adaptive: { name: "Adaptive", help: "Routes by stage, validation results, and recent outcomes." },
  local: { name: "Local only", help: "Uses the configured local model for all model calls." },
  strong: { name: "Strong only", help: "Uses the configured cloud model for all model calls." }
};
let runs = [];
let comparison = [];
let selectedRun = null;
let busy = false;

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined) node.textContent = value;
  return node;
}

function humanize(value) {
  return (value || "unknown").replace(/[_-]/g, " ").replace(/^./, first => first.toUpperCase());
}

function policyName(policy) {
  return policies[policy]?.name ?? humanize(policy);
}

function badge(value, label = humanize(value)) {
  const node = element("span", "badge", label);
  node.dataset.status = value;
  return node;
}

function count(value) {
  return Number.isFinite(value) ? integer.format(value) : "Unknown";
}

function time(value) {
  if (!Number.isFinite(value)) return "Unknown";
  if (value < 1000) return `${integer.format(value)} ms`;
  return `${(value / 1000).toFixed(2)} s`;
}

function cost(value) {
  return Number.isFinite(value) ? currency.format(value) : "Unknown";
}

function createdAt(value) {
  if (!value) return "Unknown";
  const date = new Date(value);
  return Number.isFinite(date.getTime()) ? date.toLocaleString() : "Unknown";
}

function showNotice(message = "") {
  notice.hidden = !message;
  notice.textContent = message;
}

async function request(path, body) {
  const options = body ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  } : {};
  const response = await fetch(path, options);
  const data = await response.json().catch(() => null);
  if (!response.ok || !data || data.error) {
    throw new Error(data?.error || `Server request failed (${response.status}).`);
  }
  return data;
}

function showView(view) {
  const currentView = ["history", "compare"].includes(view) ? view : "workbench";
  for (const panel of document.querySelectorAll(".view")) {
    panel.hidden = panel.id !== currentView;
  }
  for (const link of document.querySelectorAll(".nav a")) {
    if (link.hash === `#${currentView}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
}

function navigate(view) {
  showView(view);
  if (location.hash !== `#${view}`) history.pushState(null, "", `#${view}`);
}

function syncForm() {
  const live = form.elements.mode.value === "live";
  const policy = form.elements.policy.value;
  document.querySelector("#mode-note").textContent = live
    ? "Calls the configured model providers."
    : "Simulated model responses and usage. No provider credentials required.";
  document.querySelector("#policy-note").textContent = policies[policy].help;
  const liveNote = document.querySelector("#live-note");
  liveNote.hidden = !live;
  liveNote.textContent = policy === "local"
    ? "Local only uses Ollama. A live comparison also runs cloud policies and can send your goal and source excerpts to the cloud provider."
    : "A live run or comparison can send your goal and excerpts from your source notes to the cloud provider and incur charges.";
  document.querySelector("#benchmark-live").hidden = !live;
  runButton.lastElementChild.textContent = live ? "Run live task" : "Run task";
  compareButton.lastElementChild.textContent = live ? "Compare live policies" : "Compare policies";
  benchmarkButton.textContent = live ? "Run live comparison" : "Run comparison";
}

function renderProviders(settings) {
  const container = document.querySelector("#provider-status");
  container.replaceChildren();
  if (!settings) {
    container.append(element("p", "field-note", "Provider settings are unavailable."));
    return;
  }
  document.querySelector(".provider-dot").dataset.status =
    settings.local_configured && settings.cloud_configured ? "ready" : "partial";
  for (const [key, name] of [["local", "Local model"], ["cloud", "Cloud model"]]) {
    const row = element("div", "provider-row");
    const info = element("div");
    info.append(element("p", "", name), element("code", "", settings[`${key}_model`] || "Model unspecified"));
    const configured = settings[`${key}_configured`];
    row.append(info, badge(configured ? "ok" : "skipped", configured ? "Configured" : "Not configured"));
    container.append(row);
  }
}

function metricList(metrics) {
  const list = element("dl", "metrics");
  for (const [label, value] of metrics) {
    const item = element("div");
    item.append(element("dt", "", label), element("dd", "", value));
    list.append(item);
  }
  return list;
}

function renderStep(step, previousStep) {
  const item = element("li");
  const details = element("details", "trace-step");
  const summary = element("summary");
  const name = element("span");
  const handoff = previousStep && [previousStep.tier, step.tier].includes("local")
    && [previousStep.tier, step.tier].includes("cloud");
  name.append(element("strong", "", handoff ? `${humanize(step.stage)} · Handoff` : humanize(step.stage)));
  const model = [step.tier && humanize(step.tier), step.model].filter(Boolean).join(" · ");
  if (model) name.append(element("small", "", model));
  summary.append(name, badge(step.status));
  const info = element("div", "step-info");
  if (step.reason) info.append(element("p", "", step.reason));
  if (step.error) info.append(element("p", "step-error", step.error));
  if (step.tier !== "builtin" && step.status !== "skipped") {
    info.append(metricList([
      ["Latency", time(step.latency_ms)],
      ["Input tokens", count(step.input_tokens)],
      ["Output tokens", count(step.output_tokens)]
    ]));
  }
  if (Number.isFinite(step.reserved_cloud_tokens)) {
    info.append(element("p", "field-note", `Cloud token allowance reserved: ${count(step.reserved_cloud_tokens)}`));
  }
  if (step.prompt) {
    const prompt = element("details");
    prompt.append(element("summary", "", "Model prompt"), element("pre", "", step.prompt));
    info.append(prompt);
  }
  if (!info.hasChildNodes()) info.append(element("p", "field-note", "Stage details are unavailable."));
  details.open = Boolean(step.error) || handoff || /hand[- _]?off|rout/i.test(step.stage);
  details.append(summary, info);
  item.append(details);
  return item;
}

function emptyState(title, detail) {
  const empty = element("div", "empty");
  empty.append(element("h3", "", title), element("p", "", detail));
  return empty;
}

const originalTrace = trace.firstElementChild.cloneNode(true);

function renderTrace(run) {
  selectedRun = run;
  trace.replaceChildren();
  if (!run) {
    traceState.textContent = busy ? "Running" : "Awaiting run";
    traceState.dataset.status = "";
    const empty = originalTrace.cloneNode(true);
    if (busy) {
      empty.querySelector("h3").textContent = "Running task";
      empty.querySelector("p").textContent = "The trace will appear after model calls complete.";
    }
    trace.append(empty);
    return;
  }
  traceState.textContent = humanize(run.status);
  traceState.dataset.status = run.status;
  const heading = element("div", "run-heading");
  heading.append(
    badge(run.mode, run.mode === "demo" ? "Demo · simulated" : humanize(run.mode)),
    badge(run.policy, policyName(run.policy)),
    element("h3", "", run.goal)
  );
  const metrics = run.metrics || {};
  trace.append(heading, metricList([
    ["Total latency", time(metrics.latency_ms)],
    ["Cloud tokens", count(metrics.cloud_tokens)],
    ["Local inference", time(metrics.local_inference_ms)],
    ["Cloud spend", run.mode === "demo" ? "Unpriced" : cost(metrics.cloud_cost_usd)],
    ["Validation rejections", count(metrics.validation_rejections)],
    ["Cloud token budget", count(run.budget)]
  ]));
  if (metrics.cloud_tokens === null && Number.isFinite(metrics.cloud_tokens_known)) {
    trace.append(element("p", "field-note usage-note", `Cloud usage is incomplete. ${count(metrics.cloud_tokens_known)} tokens were reported.`));
  }
  const steps = element("ol", "trace-list");
  const attempts = run.steps || [];
  attempts.forEach((step, index) => steps.append(renderStep(step, attempts[index - 1])));
  if (steps.children.length) trace.append(steps);
  const result = element("section", "result");
  result.append(element("h3", "", "Final response"));
  if (run.result) result.append(element("pre", "", run.result));
  else result.append(element("p", "step-error", run.error || "No final response was produced."));
  trace.append(result);
  if (run.evidence?.length) {
    const sources = element("details", "sources");
    const list = element("dl");
    for (const source of run.evidence) {
      list.append(element("dt", "", source.id), element("dd", "", source.text));
    }
    sources.append(element("summary", "", "Source excerpts"), list);
    trace.append(sources);
  }
}

function dataTable(headings, rows) {
  const wrap = element("div", "table-wrap");
  const table = element("table");
  const head = table.createTHead().insertRow();
  for (const label of headings) {
    const cell = element("th", "", label);
    cell.scope = "col";
    head.append(cell);
  }
  const body = table.createTBody();
  for (const cells of rows) {
    const row = body.insertRow();
    for (const [index, value] of cells.entries()) {
      const cell = element(index === 0 ? "th" : "td");
      if (index === 0) cell.scope = "row";
      cell.append(value);
      row.append(cell);
    }
  }
  wrap.append(table);
  return wrap;
}

function traceButton(run) {
  const button = element("button", "secondary compact", "Open trace");
  button.type = "button";
  button.setAttribute("aria-label", `Open ${policyName(run.policy)} trace for ${run.goal}`);
  button.addEventListener("click", () => {
    renderTrace(run);
    navigate("workbench");
    document.querySelector("#trace-title").focus({ preventScroll: true });
    document.querySelector(".trace-panel").scrollIntoView({ block: "nearest" });
  });
  return button;
}

function renderHistory() {
  const container = document.querySelector("#history-content");
  document.querySelector("#history-count").textContent = `${runs.length} ${runs.length === 1 ? "run" : "runs"}`;
  if (!runs.length) {
    container.replaceChildren(emptyState("No runs yet", "Completed and failed runs appear here after execution."));
    return;
  }
  const rows = runs.map(run => [
    run.goal,
    createdAt(run.created_at),
    humanize(run.mode),
    policyName(run.policy),
    badge(run.status),
    element("span", "metric-cell", count(run.metrics?.cloud_tokens)),
    traceButton(run)
  ]);
  container.replaceChildren(dataTable(["Goal", "Started", "Mode", "Policy", "Status", "Cloud tokens", "Trace"], rows));
}

function renderComparison() {
  if (!comparison.length) return;
  const container = document.querySelector("#compare-content");
  const first = comparison[0];
  const heading = element("div", "table-title");
  heading.append(
    element("strong", "", first.goal),
    badge(first.mode, first.mode === "demo" ? "Demo · simulated" : humanize(first.mode))
  );
  const rows = comparison.map(run => [
    policyName(run.policy),
    badge(run.status),
    element("span", "metric-cell", time(run.metrics?.latency_ms)),
    element("span", "metric-cell", count(run.metrics?.cloud_tokens)),
    element("span", "metric-cell", time(run.metrics?.local_inference_ms)),
    element("span", "metric-cell", run.mode === "demo" ? "Unpriced" : cost(run.metrics?.cloud_cost_usd)),
    element("span", "metric-cell", count(run.metrics?.validation_rejections)),
    traceButton(run)
  ]);
  const table = dataTable(["Policy", "Status", "Total latency", "Cloud tokens", "Local inference", "Cloud spend", "Rejections", "Trace"], rows);
  const note = first.mode === "demo"
    ? "Demo usage and timings are simulated."
    : "Cloud spend is an estimate when pricing and provider usage are available.";
  container.replaceChildren(heading, element("p", "benchmark-note", note), table);
}

function mergeRuns(incoming) {
  const byId = new Map();
  for (const run of [...incoming, ...runs]) if (!byId.has(run.id)) byId.set(run.id, run);
  runs = [...byId.values()].sort((a, b) => (b.created_at || "").localeCompare(a.created_at || ""));
  renderHistory();
}

async function execute(compare) {
  if (busy) return;
  const goal = form.elements.goal;
  const notes = form.elements.notes;
  goal.setCustomValidity(goal.value.trim() ? "" : "Enter a goal.");
  notes.setCustomValidity(notes.value.trim() ? "" : "Enter at least one source note.");
  if (!form.checkValidity()) {
    navigate("workbench");
    form.reportValidity();
    return;
  }
  const body = {
    goal: goal.value.trim(),
    notes: notes.value,
    policy: form.elements.policy.value,
    mode: form.elements.mode.value,
    budget: form.elements.budget.valueAsNumber
  };
  showNotice();
  busy = true;
  for (const button of [runButton, compareButton, benchmarkButton]) button.disabled = true;
  const busyPanel = document.querySelector(compare ? "#compare" : ".trace-panel");
  busyPanel.setAttribute("aria-busy", "true");
  if (compare) {
    navigate("compare");
    document.querySelector("#compare-content").replaceChildren(
      emptyState("Running comparison", "Each policy is running with the same task and budget.")
    );
  } else renderTrace(null);
  try {
    if (compare) {
      const data = await request("/api/compare", body);
      comparison = data.runs;
      mergeRuns([...comparison].reverse());
      renderComparison();
      if (comparison.length) renderTrace(comparison[0]);
    } else {
      const run = await request("/api/run", body);
      mergeRuns([run]);
      renderTrace(run);
    }
  } catch (error) {
    showNotice(error.message);
    if (compare && comparison.length) renderComparison();
    else if (compare) {
      document.querySelector("#compare-content").replaceChildren(
        emptyState("Comparison unavailable", "The latest comparison failed. Run it again when ready.")
      );
    } else {
      traceState.textContent = "Request failed";
      traceState.dataset.status = "failed";
      trace.replaceChildren(emptyState("Run unavailable", "Relay could not retrieve a run trace."));
    }
  } finally {
    busy = false;
    busyPanel.setAttribute("aria-busy", "false");
    for (const button of [runButton, compareButton, benchmarkButton]) button.disabled = false;
  }
}

form.addEventListener("submit", event => {
  event.preventDefault();
  execute(false);
});
form.addEventListener("change", syncForm);
for (const name of ["goal", "notes"]) {
  form.elements[name].addEventListener("input", () => form.elements[name].setCustomValidity(""));
}
document.querySelector("#load-example").addEventListener("click", () => {
  for (const name of ["goal", "notes"]) {
    form.elements[name].value = example[name];
    form.elements[name].setCustomValidity("");
  }
});
compareButton.addEventListener("click", () => execute(true));
benchmarkButton.addEventListener("click", () => execute(true));
document.querySelector("#providers-open").addEventListener("click", () => providerDialog.showModal());
for (const link of document.querySelectorAll('.nav a[href^="#"]')) {
  link.addEventListener("click", event => {
    event.preventDefault();
    navigate(link.hash.slice(1));
  });
}
window.addEventListener("popstate", () => showView(location.hash.slice(1)));
window.addEventListener("hashchange", () => showView(location.hash.slice(1)));

showView(location.hash.slice(1));
syncForm();
renderHistory();
request("/api/state").then(state => {
  renderProviders(state.settings);
  mergeRuns(state.runs);
  if (runs.length && !selectedRun && !busy) renderTrace(runs[0]);
}).catch(error => {
  showNotice(error.message);
  renderProviders(null);
});
