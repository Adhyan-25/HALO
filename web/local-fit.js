(() => {
  "use strict";

  const models = [["qwen2.5:1.5b", .99], ["qwen2.5:3b", 1.9], ["qwen2.5:7b", 4.7], ["qwen2.5:14b", 9]];

  const downloads = [["gemma3:270m", .292], ["llama3.2:1b", 1.3], ...models,
    ["qwen3:4b", 2.5], ["deepseek-r1:7b", 4.7]].sort((a, b) => a[1] - b[1]);
  const modelLabel = id => id.replace("qwen2.5:", "Qwen 2.5 ").replace("qwen3:", "Qwen 3 ")
    .replace("deepseek-r1:", "DeepSeek R1 ").replace("llama3.2:", "Llama 3.2 ")
    .replace("gemma3:", "Gemma 3 ").replace(/[bm]$/, unit => unit.toUpperCase());
  const sizeLabel = size => size < .5 ? Math.round(size * 1000) + " MB" : size + " GB";

  function memory(value) {
    if (value == null || (typeof value === "string" && value.trim() === "")) return null;
    const n = (typeof value === "string" || typeof value === "number") ? Number(value) : NaN;
    if (!Number.isFinite(n) || n <= 0 || n > 4096) throw new RangeError("Enter memory above 0 and up to 4,096 GiB, or leave it blank.");
    return n;
  }

  function fitModels({ ramGiB, vramGiB, gpuType = "unknown", context = 4096 } = {}) {
    if (!["unknown", "dedicated", "shared", "none"].includes(gpuType)) throw new RangeError("Select a graphics memory type.");
    if (typeof context !== "string" && typeof context !== "number") throw new RangeError("Select a context length.");
    context = Number(context);
    if (!Number.isInteger(context) || context < 2048 || context > 16384) throw new RangeError("Context must be a whole number from 2,048 through 16,384 tokens.");
    const ram = memory(ramGiB);
    const vram = gpuType === "dedicated" ? memory(vramGiB) : null;
    const cache = context / 1024 * .12;
    const options = models.map(([model, size]) => {
      const gpuGiB = Math.ceil((size * 1.2 + cache + .55) * 100) / 100;
      const ramNeeded = Math.ceil((size * 1.4 + cache + 3.5) * 100) / 100;
      const path = vram != null && vram >= gpuGiB ? "gpu" : ram != null && ram >= ramNeeded ? "cpu" : null;
      return { model, size, gpuGiB, ramGiB: ramNeeded, path, fit: path ? "estimated-fit" : vram == null && ram == null ? "unknown" : "not-fit" };
    });
    const dedicated = options.filter(row => row.path === "gpu");
    const cpu = options.filter(row => row.path === "cpu" && row.size <= 2);
    const recommendation = dedicated.at(-1) || cpu.at(-1);
    const note = [];
    if (gpuType === "shared") note.push("Shared graphics memory is not counted separately from system RAM.");
    if (vram == null) note.push("Dedicated GPU fit is unknown.");
    if (ram == null) note.push("CPU fit is unknown.");
    return { recommended: recommendation?.model || null, note: note.join(" "), options, context };
  }

  function startingModel(report, {free_bytes, models: installed = []} = {}, smallerThan = Infinity) {
    if (!report) return null;
    const eligible = report.options.filter(row => row.path && row.size < smallerThan &&
      (row.path === "gpu" || row.size <= 2) && (installed.includes(row.model) ||
        (Number.isFinite(free_bytes) && free_bytes >= Math.round(row.size * 1e9) + 1e9)));
    return eligible.findLast(row => installed.includes(row.model)) ||
      eligible.findLast(row => row.path === "gpu") || eligible.at(-1) || null;
  }

  if (typeof module !== "undefined" && module.exports) module.exports = { fitModels, downloads, startingModel };
  if (typeof document === "undefined") return;
  const host = document.querySelector("[data-halo-local-fit]");
  if (!host) return;
  host.innerHTML = `
      <p class="field-note">Estimate a starting model from your hardware. Manual entries stay in this browser; nothing is downloaded or installed.</p>
<button type="button" class="button button-secondary compact" data-use-detected-hardware hidden>Scan this PC</button>
      <p class="field-note" role="status" data-local-fit-status></p>
      <section class="local-model-setup" id="model-downloads" data-model-setup hidden aria-label="Ollama downloads">
        <label class="field"><span class="field-title">Local model · Ollama</span>
          <select data-download-choice></select>
        </label>
        <p class="field-note" role="status" data-model-setup-status></p>
        <p class="field-note" data-fit-reason hidden></p>
        <button class="text-button" type="button" data-check-fit>Check memory before downloading</button>
        <button class="button button-secondary compact" type="button" data-smaller-model hidden></button>
        <progress data-model-setup-progress aria-label="Model download progress" hidden></progress>
        <div class="settings-actions">
          <button type="button" class="button button-secondary compact" data-model-download hidden></button>
          <button type="button" class="quiet-button" data-model-cancel hidden>Cancel download</button>
          <button type="button" class="button button-secondary compact" data-model-start hidden>Start Ollama</button>
          <button type="button" class="quiet-button" data-model-recheck hidden>Check again</button>
          <button type="button" class="button button-secondary compact" data-model-use hidden>Use in Workbench</button>
          <a href="https://ollama.com/download/windows" target="_blank" rel="noopener noreferrer" class="text-link" data-model-ollama hidden>Get Ollama for Windows</a>
        </div>
      </section>
      <details data-manual-fit open><summary>Enter hardware manually</summary>
      <form>
        <div class="model-library-controls">
          <label class="field"><span class="field-title">System RAM (GiB)</span>
            <input name="ramGiB" type="number" min="0.1" max="4096" step="any" placeholder="Unknown"></label>
          <label class="field"><span class="field-title">Graphics memory</span>
            <select name="gpuType"><option value="unknown">Unknown</option><option value="dedicated">Dedicated VRAM</option><option value="shared">Shared / integrated</option><option value="none">No GPU</option></select></label>
          <label class="field"><span class="field-title">Dedicated VRAM (GiB)</span>
            <input name="vramGiB" type="number" min="0.1" max="4096" step="any" placeholder="Unknown" disabled></label>
          <label class="field"><span class="field-title">Context window</span>
            <select name="context"><option value="2048">2,048 tokens</option><option value="4096" selected>4,096 tokens</option><option value="8192">8,192 tokens</option><option value="16384">16,384 tokens</option></select></label>
        </div>
        <div class="settings-actions">
          <button type="submit" class="quiet-button">Estimate fit</button>
        </div>
      </form>
      </details>
      <details><summary>Advanced fit details</summary>
      <p class="field-note" data-detected-profile hidden></p>
      <ul data-local-fit-results></ul>
      <p class="field-note">Estimates include quantized weights, context-cache headroom and runtime overhead. Shared GPU memory is not added to system RAM. Other apps may reduce available memory; fit does not predict throughput. <a class="text-link" href="https://ollama.com/library/qwen2.5/tags" target="_blank" rel="noopener noreferrer">Ollama model sizes</a></p>
      </details>
    `;
  const form = host.querySelector("form");
  const status = host.querySelector("[data-local-fit-status]");
  const list = host.querySelector("[data-local-fit-results]");
  const detected = host.querySelector("[data-use-detected-hardware]");
  const profile = host.querySelector("[data-detected-profile]");
  const setup = host.querySelector("[data-model-setup]");
  const browse = document.querySelector("#library-download");
  const choice = setup.querySelector("[data-download-choice]");
  const start = setup.querySelector("[data-model-start]");
  const options = downloads.map(([id, size]) => new Option(modelLabel(id) + " · " + sizeLabel(size), id));
  choice.replaceChildren(...options);
  const setupStatus = setup.querySelector("[data-model-setup-status]");
  const progress = setup.querySelector("[data-model-setup-progress]");
  const download = setup.querySelector("[data-model-download]");
  const cancel = setup.querySelector("[data-model-cancel]");
  const recheck = setup.querySelector("[data-model-recheck]");
  const useModel = setup.querySelector("[data-model-use]");
  const ollama = setup.querySelector("[data-model-ollama]");
  let useInstalled, recommended, installed, timer, currentRequest = 0, refreshed = "";
  let estimate = null;
  const reason = setup.querySelector("[data-fit-reason]");
  const smaller = setup.querySelector("[data-smaller-model]");
  const checkFit = setup.querySelector("[data-check-fit]");
  checkFit.onclick = () => {
    host.closest("details").open = true;
    detected.focus();
    host.scrollIntoView({block:"center"});
  };

  function explainChoice(model, data) {
    const size = downloads.find(([id]) => id === model)?.[1];
    const row = estimate?.options.find(item => item.model === model);
    const failed = data.pull?.model === model && data.pull.state === "error";
    const diskOK = data.models?.includes(model) ||
      (Number.isFinite(data.free_bytes) && data.free_bytes >= Math.round(size * 1e9) + 1e9);
    const alternative = startingModel(estimate, data, size);
    reason.hidden = false;
    if (row?.path) {
      const memory = row.path === "gpu" ? row.gpuGiB + " GiB dedicated VRAM" : row.ramGiB + " GiB RAM";
      reason.textContent = "Estimated need at " + estimate.context + " tokens · " + memory +
        ". Other apps can reduce available memory.";
    } else if (row?.fit === "not-fit") {
      reason.textContent = "This model may exceed your memory. Try a smaller model or estimate a shorter context.";
    } else {
      reason.textContent = estimate && !row ? "Memory estimates are only available for the listed Qwen 2.5 models."
        : "Memory fit unknown. Scan this PC or enter your memory to get a suggestion.";
    }
    if ((!diskOK || failed || !row?.path) && alternative) {
      smaller.textContent = "Try " + modelLabel(alternative.model) + " · " +
        (data.models?.includes(alternative.model) ? "installed" : sizeLabel(alternative.size));
      smaller.hidden = false;
      smaller.onclick = () => openDownloads(alternative.model);
    }
  }

  function setupControls({ message, showDownload = false, showCancel = false, showRetry = false,
                           showOllama = false, ready = false, pull } = {}) {
    setupStatus.textContent = message;
    reason.hidden = smaller.hidden = true;
    checkFit.hidden = Boolean(pull) || ready;
    start.hidden = true;
    choice.disabled = Boolean(pull);
    download.hidden = !showDownload;
    cancel.hidden = !showCancel;
    recheck.hidden = !showRetry;
    ollama.hidden = !showOllama;
    useModel.hidden = !ready;
    progress.hidden = !pull;
    if (pull?.total > 0) {
      progress.max = pull.total;
      progress.value = pull.completed;
    } else progress.removeAttribute("value");
  }

  async function setupRequest(action, body) {
    const response = await fetch("/api/local-models/" + action, {
      cache: "no-store", redirect: "error", signal: AbortSignal.timeout(action === "start" ? 23000 : 6500),
      headers: { "X-HALO-Setup": "1", ...(body ? { "Content-Type": "application/json" } : {}) },
      ...(body ? { method: "POST", body: JSON.stringify(body) } : {}),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Model setup is unavailable.");
    return result;
  }

  async function refreshSetup(autoStart = false, suggest = false) {
    clearTimeout(timer);
    const request = ++currentRequest;
    if (!useInstalled || !recommended) return;
    setup.hidden = false;
    browse.setAttribute("aria-expanded", "true");
    choice.value = recommended;
    let model = recommended;
    installed = null;
    try {
      const data = await setupRequest("setup");
      if (request !== currentRequest) return;
      const pull = data.pull || {};
      if (suggest && data.running && !["pulling","canceling"].includes(pull.state)) {
        const fit = startingModel(estimate, data);
        if (fit) {
          choice.value = model = recommended = fit.model;
          status.textContent = "Suggested starting model: " + model + ". " +
            (data.models?.includes(model) ? "Already installed." : "About " + sizeLabel(fit.size) + " to download.") +
            " " + estimate.note;
        } else if (estimate) {
          status.textContent = "No confirmed download fits both the memory estimate and available disk space. " + estimate.note;
        }
      }
      for (const option of options) {
        const [id, size] = downloads.find(([name]) => name === option.value);
        option.textContent = modelLabel(id) + " · " + (data.models?.includes(id) ? "Installed" : sizeLabel(size));
      }
      if (["pulling", "canceling"].includes(pull.state)) {
        if (downloads.some(([id]) => id === pull.model)) choice.value = recommended = pull.model;
        const progressText = pull.total > 0 ? " · " + Math.floor(100 * pull.completed / pull.total) + "%" : "…";
        setupControls({ message: pull.state === "canceling" ? "Stopping the download…" : "Downloading " + recommended + progressText,
                        showCancel: pull.state === "pulling", pull });
        timer = setTimeout(refreshSetup, 1000);
      } else if (!data.running) {
        if (autoStart && data.installed) return startOllama();
        setupControls({ message: data.installed ? "Start Ollama to check installed models."
          : "Run HALO-Setup.exe with Ollama selected, or get Ollama separately. Then check again.",
          showRetry: true, showOllama: !data.installed });
        start.hidden = !data.installed;
      } else if (data.models?.includes(model)) {
        installed = model;
        setupControls({ message: "Ready to chat. Use this model in Workbench when you’re ready.", ready: true });
        if (refreshed !== model) {
          await useInstalled(model, false);
          refreshed = model;
        }
      } else {
        const size = downloads.find(([id]) => id === model)?.[1];
        const diskOK = Number.isFinite(data.free_bytes) && data.free_bytes >= (size + 1) * 1e9;
        download.textContent = "Download model (about " + sizeLabel(size) + ")";
        const freeGB = Math.floor(data.free_bytes / 1e8) / 10;
        let message = "Download once to chat with this model on your computer. " + freeGB + " GB free on the Ollama drive.";
        if (!diskOK) message = Number.isFinite(data.free_bytes)
          ? "Free up some space, then check again. You need about " + (size + 1).toFixed(1) + " GB free; " + freeGB + " GB is available."
          : "HALO couldn’t check space on the Ollama drive. No download was started.";
        else if (pull.model === model && pull.state === "error") message = pull.error || "The download didn’t finish. Try again.";
        else if (pull.model === model && pull.state === "canceled") message = "Download canceled. You can try again when you’re ready.";
        setupControls({ message, showDownload: diskOK, showRetry: !diskOK });
        explainChoice(model, data);
      }
    } catch {
      if (request === currentRequest) setupControls({ message: "Couldn’t check setup. Open Ollama and try again.", showRetry: true });
    }
  }

  async function startOllama() {
    const request = ++currentRequest;
    setupControls({ message: "Starting Ollama on this PC…" });
    choice.disabled = true;
    try {
      await setupRequest("start", {});
      if (request === currentRequest) await refreshSetup();
    } catch (error) {
      if (request === currentRequest) setupControls({ message: error.message, showRetry: true });
    }
  }

  function openDownloads(id) {
    if (!useInstalled) return;
    if (!choice.disabled) recommended = id || recommended || "qwen2.5:3b";
    setup.hidden = false;
    browse.setAttribute("aria-expanded", "true");
    if (!choice.disabled) {
      setupControls({ message: "Checking installed models…" });
      void refreshSetup(true);
      choice.focus({ preventScroll: true });
    }
    if (id) browse.scrollIntoView({ block: "center" });
  }
  start.addEventListener("click", startOllama);
  choice.addEventListener("change", () => {
    recommended = choice.value;
    setupControls({ message: "Checking installed models…" });
    void refreshSetup();
  });
  browse.addEventListener("click", () => {
    if (setup.hidden) return openDownloads();
    ++currentRequest;
    clearTimeout(timer);
    setup.hidden = true;
    choice.disabled = false;
    browse.setAttribute("aria-expanded", "false");
  });

  download.addEventListener("click", async () => {
    const model = recommended;
    setupControls({ message: "Starting the approved download…" });
    choice.disabled = true;
    try { await setupRequest("pull", { model }); await refreshSetup(); }
    catch (error) { setupControls({ message: error.message, showRetry: true }); }
  });
  cancel.addEventListener("click", async () => {
    clearTimeout(timer);
    ++currentRequest;
    setupControls({ message: "Stopping the download…" });
    try { await setupRequest("cancel", {}); await refreshSetup(); }
    catch { setupControls({ message: "Couldn’t cancel yet. Check the download again.", showRetry: true }); }
  });
  recheck.addEventListener("click", () => { setupControls({ message: "Checking Ollama…" }); void refreshSetup(); });
  useModel.addEventListener("click", async () => {
    if (!installed) return;
    setupControls({ message: "Opening Workbench…" });
    try { await useInstalled(installed, true); }
    catch (error) { setupControls({ message: error.message, showRetry: true }); }
  });
  const field = name => form.elements.namedItem(name);
  const sync = () => { field("vramGiB").disabled = field("gpuType").value !== "dedicated"; };
  const labels = { gpu: "Dedicated GPU estimate fits", cpu: "CPU estimate fits" };
  function show() {
    list.replaceChildren();
    try {
      const result = fitModels(Object.fromEntries(new FormData(form)));
      estimate = result;
      if (useInstalled && !choice.disabled) {
        recommended = result.recommended || recommended;
        if (recommended) {
          setupControls({ message:"Checking disk space and installed models…" });
          void refreshSetup(false, Boolean(result.recommended));
        }
      }
      status.textContent = (result.recommended
        ? "Suggested starting model: " + result.recommended + "."
        : "No model recommendation from the supplied memory.") + (result.note ? " " + result.note : "");
      for (const row of result.options) {
        const li = document.createElement("li");
        const explanation = (row.path && labels[row.path]) || (row.fit === "unknown" ? "Fit unknown" : "No fit on supplied memory");
        li.textContent = row.model + " · " + explanation + " · about "
          + row.gpuGiB.toFixed(2) + " GiB VRAM or " + row.ramGiB.toFixed(2) + " GiB RAM";
        list.append(li);
      }
    } catch (error) {
      status.textContent = error.message;
    }
  }
  form.addEventListener("input", () => {
    estimate = null;
    list.replaceChildren();
    status.textContent = "Choose Estimate fit to apply your changes.";
    reason.hidden = smaller.hidden = true;
  });
  field("gpuType").addEventListener("change", sync);
  form.addEventListener("submit", event => { event.preventDefault(); show(); });
  window.HaloLocalFit = { modelLabel, downloads, openDownloads, sizeLabel,
    smallerModel(id) {
      const size = downloads.find(([name]) => name === id)?.[1];
      if (!useInstalled || !size) return null;
      return downloads.findLast(([, gb]) => gb < size && gb <= 1.9)?.[0] || null;
    }, enableScan(onInstalled) {
    if (!["127.0.0.1", "localhost"].includes(location.hostname)) return;
    useInstalled = onInstalled;
    document.querySelector(".model-library-header p").textContent =
      "Download a model to chat on this PC, or connect a cloud provider with your API key.";
    const connect = document.querySelector("#library-connect");
    connect.before(browse);
    connect.classList.replace("button-primary", "button-secondary");
    browse.classList.replace("button-secondary", "button-primary");
    browse.hidden = false;
    document.querySelector("#library-local-guide").hidden = true;
    browse.closest(".model-library-connections").after(setup);
    host.querySelector("[data-manual-fit]").open = false;
    detected.hidden = false;
  } };
  detected.addEventListener("click", async () => {
    if (detected.hidden || detected.getAttribute("aria-disabled") === "true") return;
    detected.setAttribute("aria-disabled", "true");
    status.textContent = "Scanning this PC locally…";
    list.replaceChildren();
    profile.hidden = true;
    estimate = null;
    reason.hidden = smaller.hidden = true;
    try {
      const response = await fetch("/api/desktop-hardware", {
        method: "POST", cache: "no-store", redirect: "error", signal: AbortSignal.timeout(4000)
      });
      const { hardware } = response.ok ? await response.json() : {};
      if (!hardware || ![hardware.cpu, hardware.ram_gb, hardware.gpu?.name].some(Boolean)) {
        throw new Error("No local hardware readings");
      }
      // Scanning fills only blank fields; keep chosen inputs authoritative.
      if (!field("ramGiB").value && typeof hardware.ram_gb === "number") field("ramGiB").value = hardware.ram_gb;
      const detectedType = hardware.gpu?.memory_type;
      if (field("gpuType").value === "unknown" && ["dedicated", "shared"].includes(detectedType)) {
        field("gpuType").value = detectedType;
      }
      if (!field("vramGiB").value && field("gpuType").value === "dedicated" && detectedType === "dedicated") {
        field("vramGiB").value = hardware.gpu.vram_gb ?? "";
      }
      const gib = value => typeof value === "number" ? value + " GiB" : "unknown";
      profile.textContent = [
        "CPU: " + (hardware.cpu || "unknown"), "RAM: " + gib(hardware.ram_gb),
        "GPU: " + (hardware.gpu?.name || "unknown"),
        "Dedicated VRAM: " + (detectedType === "shared" ? "not measured separately (shared graphics)" : gib(hardware.gpu?.vram_gb))
      ].join(" · ");
      profile.hidden = false;
      sync();
      show();
    } catch {
      status.textContent = "Could not scan this PC. Enter known memory manually to estimate fit.";
    } finally {
      detected.removeAttribute("aria-disabled");
    }
  });
})();
