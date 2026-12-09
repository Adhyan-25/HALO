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

  const amount = n => typeof n === "number" && Number.isFinite(n) && n >= 0;
  function summarizeHistory(runs) {
    const totals = () => ({ runCount: 0, knownTokens: 0, cloudCalls: 0, unknownCallRuns: 0,
      estimatedUSD: 0, unknownTokenRuns: 0, unknownCostRuns: 0 });
    const summary = totals(), daily = new Map(), ids = new Set();
    for (const run of Array.isArray(runs) ? runs : []) {
      if (!run || typeof run.id !== "string" || !run.id || ids.has(run.id) || run.mode === "demo" ||
        !["completed", "failed", "partial"].includes(run.status)) continue;
      ids.add(run.id);
      const m = run.metrics ?? {};
      const day = typeof run.created_at === "string" && Number.isFinite(Date.parse(run.created_at))
        ? new Date(run.created_at).toISOString().slice(0, 10) : null;
      if (day && !daily.has(day)) daily.set(day, { day, ...totals() });
      for (const target of [summary, ...(day ? [daily.get(day)] : [])]) {
        target.runCount++;
        // The execution aggregate already includes billed retries; never add steps again.
        if (amount(m.cloud_calls)) target.cloudCalls += m.cloud_calls; else target.unknownCallRuns++;
        if (amount(m.cloud_tokens)) target.knownTokens += m.cloud_tokens;
        else {
          target.unknownTokenRuns++;
          if (amount(m.cloud_tokens_known)) target.knownTokens += m.cloud_tokens_known;
        }
        if (amount(m.cloud_cost_usd)) target.estimatedUSD += m.cloud_cost_usd; else target.unknownCostRuns++;
      }
    }
    return { ...summary, days: [...daily.values()].sort((a, b) => b.day.localeCompare(a.day)) };
  }

  const api = { describe, summarizeHistory };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else globalThis.RelayCloudUsage = api;
})();
