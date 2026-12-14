(() => {
  "use strict";

  const labels = {
    connection: { "no-selection": "No model selected", "not-configured": "Not configured", configured: "Configured", unknown: "Unknown" },
    declaration: { unknown: "Unknown", "provider-declared": "Provider-declared", "format-only": "JSON formatting declared; schema support unknown" },
    contract: { "not-tested": "Not tested", passed: "Harness contract passed", failed: "Harness contract failed" },
  };
  let entries = [];
  try {
    const saved = JSON.parse(sessionStorage.getItem("halo.harness.entries.v1") || "null");
    if (saved && Number.isFinite(saved.at) && Date.now() >= saved.at && Date.now() - saved.at < 5 * 60 * 1000 &&
      Array.isArray(saved.entries)) entries = saved.entries.slice(0, 60).filter(entry =>
        typeof entry?.label === "string" && entry.label.length <= 120 &&
        HaloHarness.assessCompatibility(entry).connection === "configured");
  } catch { /* No configuration record is necessary to try the offline examples. */ }
  const models = document.querySelector("#harness-model-select");
  function renderModelEvidence() {
    const entry = models.value === "" ? null : entries[Number(models.value)];
    const readiness = HaloHarness.assessCompatibility({ selection: entry?.selection, catalogue: entry?.catalogue });
    readiness.contract = HaloHarness.recentWorkbenchContract(entry?.selection, entry?.lastCheck);
    const evidence = HaloHarness.capabilityRegistryEntry({...entry, observation: entry?.lastCheck});
    document.querySelector("#harness-model-details").textContent = entry ?
      [evidence.locality === "local" ? "Local" : "Cloud", "Tools " + evidence.tools, "Vision " + evidence.vision,
        evidence.contextTokens ? evidence.contextTokens + " context tokens" : "Context limit unknown", evidence.version]
        .filter(Boolean).join(" · ") : "Select a configured model";
    for (const [key, state] of Object.entries(readiness)) {
      document.querySelector("#harness-" + key).textContent = labels[key][state];
    }
  }
  entries.forEach((entry, i) => models.append(new Option(entry.label, String(i))));
  if (entries.length) {
    models.value = "0";
    document.querySelector("#harness-config-note").textContent = "Snapshot from Workbench. Opening this page does not run a model.";
  }
  models.addEventListener("change", renderModelEvidence);
  renderModelEvidence();

  const form = document.querySelector("#harness-fixture");
  const result = document.querySelector("#harness-fixture-result");
  const messages = {
    "answer-or-handoff": "The sample must include nonempty answer and handoff text within the length limits.",
    json: "The sample is not valid JSON.",
    "response-size": "The sample is not usable within the validator’s size limit.",
  };
  form.querySelector("button").disabled = false;
  form.addEventListener("submit", event => {
    event.preventDefault();
    const checked = HaloHarness.runFixture(document.querySelector("#harness-fixture-choice").value);
    if (!checked) return;
    result.textContent = checked.state === "passed"
      ? "Sample passed. This checks the validator, not a model."
      : "Sample failed. " + messages[checked.issue];
  });

  const manualForm = document.querySelector("#harness-manual-trial");
  const manualReply = document.querySelector("#harness-manual-reply");
  const manualResult = document.querySelector("#harness-manual-result");
  manualForm.querySelector("button").disabled = false;
  manualReply.addEventListener("input", () => { manualResult.textContent = ""; });
  manualForm.addEventListener("submit", event => {
    event.preventDefault();
    const checked = HaloHarness.checkManualTrial(manualReply.value);
    manualResult.textContent = checked.state === "passed"
      ? checked.answer === "match" ? "Format passed. Answer matches the sample."
        : "Format passed. Answer does not match the sample."
      : "Format failed. " + messages[checked.issue];
  });

  const runController = document.querySelector("#harness-controller-run");
  const controllerStyle = document.querySelector("#harness-controller-style");
  const controllerResult = document.querySelector("#harness-controller-result");
  runController.addEventListener("click", async () => {
    const doSearch = controllerStyle.value === "search-first";
    const sample = await HaloDocumentHarness.runDocumentHarness({
      question: "What is the attendance requirement in the sample?", maxTurns: 4,
      sources: [{ id: "attendance", text: "This fictional course requires 75% attendance." }],
      controller: async ({ observations }) => {
        if (doSearch && !observations.length) return { type: "search", query: "attendance" };
        if (!observations.some(entry => entry.type === "read")) return { type: "read", id: "attendance" };
        return { type: "answer", text: "The sample requires 75% attendance.", citations: ["attendance"] };
      },
    });
    controllerResult.textContent = sample.state === "completed"
      ? sample.trace.map(step => step.type === "search" ? "Search" : "Read " + step.id).join(" → ")
        + " → Answer: " + sample.answer + " [sample:" + sample.citations.join(", ") + "]"
      : "The fixture stopped: " + sample.state + ".";
  });

  const replayForm = document.querySelector("#harness-action-replay");
  const replayReply = document.querySelector("#harness-action-reply");
  const replayResult = document.querySelector("#harness-action-result");
  const replayIssues = {
    input: "Paste a raw JSON array with exactly three actions.",
    actions: "Expected Search, then Read, then Answer with only the sample citation.",
    search: "The search did not find the sample source.",
  };
  let replayRevision = 0;
  replayForm.querySelector("button").disabled = false;
  replayReply.addEventListener("input", () => {
    ++replayRevision;
    replayResult.textContent = "";
  });
  replayForm.addEventListener("submit", async event => {
    event.preventDefault();
    const revision = ++replayRevision;
    const checked = await HaloDocumentHarness.checkActionReplay(replayReply.value);
    if (revision !== replayRevision) return;
    replayResult.textContent = checked.state === "passed"
      ? "Tool sequence passed. " + (checked.answer === "match"
          ? "Answer matches the sample." : "Answer does not match the sample.")
      : "Tool sequence failed. " + replayIssues[checked.issue];
  });

  const trialForm = document.querySelector("#harness-document-trial");
  const trialStatus = document.querySelector("#harness-document-status");
  const trialEvidence = document.querySelector("#harness-document-evidence");
  trialForm.querySelector("button").disabled = false;
  trialForm.addEventListener("submit", async event => {
    event.preventDefault();
    const run = await HaloDocumentHarness.runPastedDocumentTrial({
      query: document.querySelector("#harness-document-query").value,
      document: document.querySelector("#harness-document-text").value,
    });
    trialEvidence.textContent = run.state === "completed" ? run.answer : "";
    trialEvidence.hidden = run.state !== "completed";
    trialStatus.textContent = run.state === "completed"
      ? `Search → Read → Quote (${run.citations[0].replace("section-", "passage ")})`
      : run.state === "no-match" ? "No matching passage. Try a word that appears in the sample."
      : "Enter a keyword and up to 24 nonempty lines (4,500 characters per line).";
  });

  const whatIf = document.querySelector("#harness-what-if");
  const whatIfStatus = document.querySelector("#harness-what-if-status");
  const whatIfResults = document.querySelector("#harness-what-if-results");
  whatIf.querySelector("button").disabled = !globalThis.HaloWhatIf;
  if (!globalThis.HaloWhatIf) whatIfStatus.textContent = "The simulator could not load.";
  whatIf.addEventListener("input", () => {
    whatIfResults.hidden = true;
    whatIfStatus.textContent = "";
  });
  whatIf.addEventListener("submit", event => {
    event.preventDefault();
    const assumptions = Object.fromEntries([...whatIf.querySelectorAll("[data-assumption]")]
      .map(input => [input.dataset.assumption, input.valueAsNumber]));
    try {
      const data = globalThis.HaloWhatIf.compare(assumptions);
      for (const row of whatIfResults.querySelectorAll("[data-metric]")) {
        const cells = row.querySelectorAll("td");
        cells[0].textContent = data["local-first"][row.dataset.metric];
        cells[1].textContent = data["cloud-only"][row.dataset.metric];
      }
      whatIfResults.hidden = false;
      whatIfStatus.textContent = `Simulated ${assumptions.requests} tasks per policy. No requests were sent.`;
    } catch {
      whatIfResults.hidden = true;
      whatIfStatus.textContent = "Enter whole numbers within the shown limits.";
    }
  });

  const loadProjects = document.querySelector("#harness-projects-check");
  const projectStatus = document.querySelector("#harness-project-status");
  const projectBrowser = document.querySelector("#harness-project-browser");
  let projectRequest = 0;
  function make(tag, value, parent = projectBrowser) {
    const node = document.createElement(tag);
    node.textContent = value;
    parent.append(node);
    return node;
  }
  async function getProject(path, params) {
    const url = new URL(path, location.origin);
    for (const [key, value] of Object.entries(params || {})) url.searchParams.set(key, value);
    const response = await fetch(url, { headers: { "X-HALO-Project": "read-only" },
      cache: "no-store", signal: AbortSignal.timeout(6000) });
    if (!response.ok) throw new Error("Project preview unavailable");
    return response.json();
  }
  loadProjects.addEventListener("click", async () => {
    const request = ++projectRequest;
    projectBrowser.replaceChildren();
    if (!["127.0.0.1", "localhost"].includes(location.hostname)) {
      projectStatus.textContent = "Projects are local-only. Start HALO's local server with an approved folder; hosted HALO cannot read your files.";
      return;
    }
    projectStatus.textContent = "Checking approved local folders…";
    try {
      const data = await getProject("/api/projects");
      if (request !== projectRequest) return;
      const rows = Array.isArray(data.projects) ? data.projects : [];
      projectStatus.textContent = rows.length ? "Open an approved folder to browse." : "No preview folders are open. In HALO for Windows, choose + then Project folder in Workbench.";
      const folders = make("ul", "");
      const files = make("section", "");
      for (const row of rows) {
        const item = make("li", "", folders);
        const button = make("button", row.name, item);
        button.type = "button";
        if (row.git?.head) make("span", ` · Git ${row.git.branch || "detached"} ${row.git.head.slice(0, 10)}`, item);
        button.addEventListener("click", async () => {
          const opened = ++projectRequest;
          files.replaceChildren();
          projectStatus.textContent = "Listing files…";
          try {
            const contents = await getProject("/api/projects/files", { project: row.id });
            if (opened !== projectRequest) return;
            const listed = Array.isArray(contents.files) ? contents.files.filter(item => typeof item?.path === "string") : [];
            projectStatus.textContent = listed.length ? "Select a file to preview locally." : "No readable project files found.";
            if (!listed.length) return;
            const label = make("label", "Filter filenames", files);
            label.htmlFor = "harness-project-filter";
            const filter = make("input", "", label);
            filter.id = "harness-project-filter";
            filter.type = "search";
            filter.autocomplete = "off";
            filter.spellcheck = false;
            filter.maxLength = 256;
            const count = make("p", "", files);
            count.id = "harness-project-count";
            count.setAttribute("role", "status");
            const list = make("ul", "", files);
            list.className = "project-file-list";
            const title = make("h3", "", files);
            title.className = "project-preview-title";
            title.hidden = true;
            const preview = make("pre", "", files);
            const filenameKey = value => value.normalize("NFC").toLowerCase();
            const names = [];
            for (const item of listed) {
              const li = make("li", "", list);
              names.push({ li, key: filenameKey(item.path) });
              const itemButton = make("button", item.path, li);
              itemButton.type = "button";
              itemButton.addEventListener("click", async () => {
                const current = ++projectRequest;
                title.hidden = true;
                preview.textContent = "";
                projectStatus.textContent = "Opening the local text preview…";
                try {
                  const file = await getProject("/api/projects/read", { project: row.id, path: item.path });
                  if (current !== projectRequest) return;
                  title.textContent = "Preview: " + item.path;
                  title.hidden = false;
                  preview.textContent = typeof file.text === "string" ? file.text || "(Empty file)" : "";
                  projectStatus.textContent = "Local preview. No content sent to a model.";
                } catch {
                  if (current === projectRequest) projectStatus.textContent = "This file cannot be previewed.";
                }
              });
            }
            function applyFilter() {
              const term = filenameKey(filter.value.trim());
              let shown = 0;
              for (const { li, key } of names) {
                const matches = key.includes(term);
                li.hidden = !matches;
                if (matches) shown++;
              }
              count.textContent = shown ? `${shown} of ${listed.length} files shown.` : "No matching files.";
            }
            filter.addEventListener("input", applyFilter);
            applyFilter();
          } catch {
            if (opened === projectRequest) projectStatus.textContent = "Could not list this approved folder.";
          }
        });
      }
    } catch {
      if (request === projectRequest) projectStatus.textContent = "Projects are not available on this server.";
    }
  });
})();
