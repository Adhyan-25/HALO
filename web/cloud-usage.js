/* Shared accounting presentation: unknown usage stays unknown. */
(function () {
  "use strict";
  function describe(tokens, budget) {
    if (!Number.isFinite(tokens) || tokens < 0) return { label: "Unknown", fill: 0 };
    if (!Number.isFinite(budget) || budget < 0) return { label: "Set limit", fill: 0 };
    if (budget === 0) return { label: "0% left", fill: 0 };
    const percent = Math.max(0, Math.round((1 - tokens / budget) * 1000) / 10);
    return { label: percent + "% left", fill: percent };
  }

  const api = { describe };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else globalThis.RelayCloudUsage = api;
})();
