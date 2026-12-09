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
  const UTC_DAY_MS = 86_400_000;
  const utcDay = value => new Date(value).toISOString().slice(0, 10);

  function summarizeHistory(runs, options = {}) {
    const now = Number.isFinite(options.now) ? options.now : Date.now();
    const end = Math.floor(now / UTC_DAY_MS) * UTC_DAY_MS;
    const range = [7, 30].includes(options.days) && Math.abs(end) <= 8.64e15 - 30 * UTC_DAY_MS
      ? { start: utcDay(end - (options.days - 1) * UTC_DAY_MS), end: utcDay(end) } : null;
    let unknownDateRuns = 0;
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
      if (!day) unknownDateRuns++;
      if (range && (!day || day < range.start || day > range.end)) continue;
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
    return { ...summary, range, unknownDateRuns, days: [...daily.values()].sort((a, b) => b.day.localeCompare(a.day)) };
  }

  function reportCSV(summary) {
    const header = ["day_utc", "runs", "known_cloud_tokens", "incomplete_token_runs",
      "known_cloud_attempts", "incomplete_attempt_runs", "estimated_usd_from_priced_runs", "unpriced_runs"];
    const rows = summary.days.map(d => [d.day, d.runCount, d.knownTokens, d.unknownTokenRuns,
      d.cloudCalls, d.unknownCallRuns, d.unknownCostRuns === d.runCount ? "" : d.estimatedUSD, d.unknownCostRuns]);
    return [header, ...rows].map(row => row.join(",")).join("\r\n") + "\r\n";
  }

  const api = { describe, summarizeHistory, reportCSV };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else globalThis.RelayCloudUsage = api;
})();
