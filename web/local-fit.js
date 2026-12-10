(() => {
  "use strict";

  const models = [["qwen2.5:1.5b", .99], ["qwen2.5:3b", 1.9], ["qwen2.5:7b", 4.7], ["qwen2.5:14b", 9]];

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

  if (typeof module !== "undefined" && module.exports) module.exports = { fitModels };
  if (typeof document === "undefined") return;
  const host = document.querySelector("[data-halo-local-fit]");
  if (!host) return;
  host.innerHTML = `
      <p class="field-note">Estimate a starting model from your hardware. Manual entries stay in this browser; nothing is downloaded or installed.</p>
<button type="button" class="button button-secondary compact" data-use-detected-hardware hidden>Scan this PC</button>
      <p class="field-note" role="status" data-local-fit-status></p>
      <section class="local-model-setup" data-model-setup hidden>
        <p class="field-note" role="status" data-model-setup-status></p>
        <progress data-model-setup-progress aria-label="Model download progress" hidden></progress>
        <div class="settings-actions">
          <button type="button" class="button button-secondary compact" data-model-download hidden></button>
          <button type="button" class="quiet-button" data-model-cancel hidden>Cancel download</button>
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
  const setupStatus = setup.querySelector("[data-model-setup-status]");
  const progress = setup.querySelector("[data-model-setup-progress]");
  const download = setup.querySelector("[data-model-download]");
  const cancel = setup.querySelector("[data-model-cancel]");
  const recheck = setup.querySelector("[data-model-recheck]");
  const useModel = setup.querySelector("[data-model-use]");
  const ollama = setup.querySelector("[data-model-ollama]");
  let useInstalled, recommended, installed, timer, currentRequest = 0, refreshed = "";

  function setupControls({ message, showDownload = false, showCancel = false, showRetry = false,
                           showOllama = false, ready = false, pull } = {}) {
    setupStatus.textContent = message;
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
      cache: "no-store", redirect: "error", signal: AbortSignal.timeout(6500),
      headers: { "X-HALO-Setup": "1", ...(body ? { "Content-Type": "application/json" } : {}) },
      ...(body ? { method: "POST", body: JSON.stringify(body) } : {}),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Model setup is unavailable.");
    return result;
  }

  async function refreshSetup() {
    clearTimeout(timer);
    const request = ++currentRequest;
    if (!useInstalled || !recommended) { setup.hidden = true; return; }
    setup.hidden = false;
    const model = recommended;
    installed = null;
    try {
      const data = await setupRequest("setup");
      if (request !== currentRequest) return;
      const pull = data.pull || {};
      if (["pulling", "canceling"].includes(pull.state)) {
        setupControls({ message: pull.state === "canceling" ? "Stopping the download…" : "Downloading the model. This may take a while.",
                        showCancel: pull.state === "pulling", pull });
        timer = setTimeout(refreshSetup, 1000);
      } else if (!data.running) {
        setupControls({ message: data.installed ? "Open Ollama from the Windows Start menu, then check again."
          : "Install Ollama first. Open the official download, follow Windows’ prompts, then return and check again.",
          showRetry: true, showOllama: !data.installed });
      } else if (data.models?.includes(model)) {
        installed = model;
        setupControls({ message: "Ready to chat. Use this model in Workbench when you’re ready.", ready: true });
        if (refreshed !== model) {
          await useInstalled(model, false);
          refreshed = model;
        }
      } else {
        const size = models.find(([id]) => id === model)?.[1];
        const diskOK = Number.isFinite(data.free_bytes) && data.free_bytes >= (size + 1) * 1e9;
        download.textContent = "Download model (about " + size + " GB)";
        const freeGB = Math.floor(data.free_bytes / 1e8) / 10;
        let message = "Download once to chat with this model on your computer. " + freeGB + " GB free on the Ollama drive.";
        if (!diskOK) message = Number.isFinite(data.free_bytes)
          ? "Free up some space, then check again. You need about " + (size + 1).toFixed(1) + " GB free; " + freeGB + " GB is available."
          : "HALO couldn’t check space on the Ollama drive. No download was started.";
        else if (pull.state === "error") message = pull.error || "The download didn’t finish. Try again.";
        else if (pull.state === "canceled") message = "Download canceled. You can try again when you’re ready.";
        setupControls({ message, showDownload: diskOK, showRetry: !diskOK });
      }
    } catch {
      if (request === currentRequest) setupControls({ message: "Couldn’t check setup. Open Ollama and try again.", showRetry: true });
    }
  }

  download.addEventListener("click", async () => {
    const model = recommended;
    setupControls({ message: "Starting the approved download…" });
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
    catch { setupControls({ message: "Couldn’t open this model. Check again with Ollama running.", showRetry: true }); }
  });
  const field = name => form.elements.namedItem(name);
  const sync = () => { field("vramGiB").disabled = field("gpuType").value !== "dedicated"; };
  const labels = { gpu: "Dedicated GPU estimate fits", cpu: "CPU estimate fits" };
  function show() {
    list.replaceChildren();
    try {
      const result = fitModels(Object.fromEntries(new FormData(form)));
      recommended = result.recommended;
      if (useInstalled) void refreshSetup();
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
  field("gpuType").addEventListener("change", sync);
  form.addEventListener("submit", event => { event.preventDefault(); show(); });
  window.HaloLocalFit = { enableScan(onInstalled) {
    if (!["127.0.0.1", "localhost"].includes(location.hostname)) return;
    useInstalled = onInstalled;
    host.querySelector("[data-manual-fit]").open = false;
    detected.hidden = false;
  } };
  detected.addEventListener("click", async () => {
    if (detected.hidden || detected.getAttribute("aria-disabled") === "true") return;
    detected.setAttribute("aria-disabled", "true");
    status.textContent = "Scanning this PC locally…";
    list.replaceChildren();
    profile.hidden = true;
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
