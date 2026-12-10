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
          <button type="button" class="button button-secondary compact" data-use-detected-hardware hidden>Scan this PC</button>
          <button type="submit" class="quiet-button">Estimate fit</button>
        </div>
      </form>
      <p class="field-note" role="status" data-local-fit-status></p>
      <p class="field-note" data-detected-profile hidden></p>
      <ul data-local-fit-results></ul>
      <p class="field-note">Estimates include quantized weights, context-cache headroom and runtime overhead. Shared GPU memory is not added to system RAM. Other apps may reduce available memory; fit does not predict throughput. <a class="text-link" href="https://ollama.com/library/qwen2.5/tags" target="_blank" rel="noopener noreferrer">Ollama model sizes</a></p>
    `;
  const form = host.querySelector("form");
  const status = host.querySelector("[data-local-fit-status]");
  const list = host.querySelector("[data-local-fit-results]");
  const detected = host.querySelector("[data-use-detected-hardware]");
  const profile = host.querySelector("[data-detected-profile]");
  const field = name => form.elements.namedItem(name);
  const sync = () => { field("vramGiB").disabled = field("gpuType").value !== "dedicated"; };
  const labels = { gpu: "Dedicated GPU estimate fits", cpu: "CPU estimate fits" };
  function show() {
    list.replaceChildren();
    try {
      const result = fitModels(Object.fromEntries(new FormData(form)));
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
  window.HaloLocalFit = { enableScan() {
    if (["127.0.0.1", "localhost"].includes(location.hostname)) detected.hidden = false;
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
