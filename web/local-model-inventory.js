/* Read-only Ollama inventory. Review labels are local, exact-artifact notes, not routing preferences. */
(() => {
  const KEY = "halo.communityInventory.v1";
  const DIGEST = /^[a-f0-9]{64}$/;
  const TAG = /^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,179}$/;
  const MAX_REVIEWS = 32;

  function reviewKey(model) {
    return TAG.test(model.name) && DIGEST.test(model.digest || "") && !model.cloud_hint
      ? JSON.stringify([model.name, model.digest]) : null;
  }

  function validateReview(review) {
    if (!review || typeof review.source !== "string" || review.source.length > 220
        || typeof review.license !== "string" || review.license.length > 90) return null;
    try {
      const source = new URL(review.source);
      if (source.protocol !== "https:" || source.username || source.password || source.href.length > 220) return null;
      return { source: source.href, license: review.license.trim() };
    } catch { return null; }
  }

  function readReviews() {
    try {
      const rows = JSON.parse(localStorage.getItem(KEY) || "[]");
      if (!Array.isArray(rows)) return new Map();
      return new Map(rows.slice(-MAX_REVIEWS)
        .filter(row => Array.isArray(row) && typeof row[0] === "string" && row[0].length <= 255)
        .map(([key, value]) => [key, validateReview(value)]).filter(([, value]) => value));
    } catch { return new Map(); }
  }

  function saveReviews(reviews) {
    localStorage.setItem(KEY, JSON.stringify([...reviews].slice(-MAX_REVIEWS)));
  }

  function text(tag, value, parent) {
    const node = document.createElement(tag);
    node.textContent = value;
    parent?.append(node);
    return node;
  }

  function sizeText(bytes) {
    if (!Number.isSafeInteger(bytes) || bytes <= 0) return "Unknown";
    const scale = bytes >= 1e9 ? 1e9 : bytes >= 1e6 ? 1e6 : bytes >= 1e3 ? 1e3 : 1;
    return new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(bytes / scale)
      + " " + ({ 1: "B", 1000: "KB", 1000000: "MB", 1000000000: "GB" })[scale];
  }

  function init() {
    const host = document.querySelector("#community-inventory");
    if (!host || !host.hidden) return;
    const button = host.querySelector("#community-inventory-load");
    const status = host.querySelector("#community-inventory-status");
    const results = host.querySelector("#community-inventory-results");
    const labeled = host.querySelector("#community-labeled-models");
    const other = host.querySelector("#community-other-models");
    let models = [];
    let reviews = readReviews();

    function render() {
      labeled.replaceChildren();
      other.replaceChildren();
      for (const model of models) {
        const key = reviewKey(model);
        const review = key ? reviews.get(key) : null;
        const item = text("li", "", review ? labeled : other);
        text("strong", model.name, item);
        const meta = text("dl", "", item);
        const fields = {
          "Digest": DIGEST.test(model.digest || "") ? model.digest : "Unknown",
          "Model size": sizeText(model.size_bytes),
          "Memory fit": "Unknown",
          "Execution location": model.cloud_hint ? "Cloud-backed hint from Ollama" : "Not confirmed local",
          "Model card": review?.source || "Unverified",
          "License": review?.license || "Unknown",
        };
        for (const [label, value] of Object.entries(fields)) {
          text("dt", label, meta);
          text("dd", value, meta);
        }
        if (!key) {
          text("p", "Label unavailable without a full digest and no reported cloud backing.", item)
            .className = "field-note";
          continue;
        }

        function changeReview(next, focusID, notice) {
          const bounded = new Map([...next].slice(-MAX_REVIEWS));
          try { saveReviews(bounded); }
          catch { status.textContent = "This desktop session could not save the label."; return; }
          reviews = bounded;
          render();
          host.querySelector(focusID).focus();
          status.textContent = notice;
        }

        if (review) {
          const remove = text("button", "Remove label", item);
          remove.type = "button";
          remove.className = "button button-secondary compact";
          remove.addEventListener("click", () => {
            const next = new Map(reviews);
            next.delete(key);
            changeReview(next, "#community-other-title", "Removed the label for this exact artifact.");
          });
          continue;
        }
        const edit = text("details", "", item);
        text("summary", "Record publisher label", edit);
        const label = text("label", "", edit);
        label.className = "field";
        text("span", "HTTPS model-card URL", label);
        const input = text("input", "", label);
        input.type = "url";
        input.maxLength = 220;
        const licenseLabel = text("label", "", edit);
        licenseLabel.className = "field";
        text("span", "Publisher’s license name (optional)", licenseLabel);
        const license = text("input", "", licenseLabel);
        license.type = "text";
        license.maxLength = 90;
        const save = text("button", "Record as publisher-labeled uncensored", edit);
        save.type = "button";
        save.className = "button button-secondary compact";
        save.addEventListener("click", () => {
          const review = validateReview({ source: input.value.trim(), license: license.value });
          if (!review) { status.textContent = "Enter a valid HTTPS model-card URL."; input.focus(); return; }
          const next = new Map(reviews);
          next.set(key, review);
          changeReview(next, "#community-labeled-title", "Label recorded. Routing wasn’t changed.");
        });
      }
      if (!labeled.children.length) text("li", "No publisher labels recorded.", labeled);
      if (!other.children.length) text("li", "No other entries reported.", other);
      results.hidden = false;
    }

    button.addEventListener("click", async () => {
      button.disabled = true;
      results.hidden = true;
      status.textContent = "Reading Ollama metadata…";
      try {
        const response = await fetch("/api/local-model-inventory", {
          cache: "no-store", redirect: "error", signal: AbortSignal.timeout(4000),
        });
        if (!response.ok) throw new Error("unavailable");
        const value = await response.json();
        if (value.state !== "ready" || !Array.isArray(value.models)) throw new Error("unavailable");
        models = value.models.filter(model => typeof model?.name === "string" && TAG.test(model.name)).slice(0, 100);
        render();
        status.textContent = value.truncated ? "Showing up to 100 reported tags." :
          models.length ? "Inventory loaded." : "Ollama did not report any entries.";
        button.textContent = "Refresh inventory";
      } catch {
        status.textContent = "Inventory unavailable. Check that Ollama is running and try again.";
      } finally {
        button.disabled = false;
      }
    });
    host.hidden = false;
  }
  window.HaloLocalInventory = { init };
})();
