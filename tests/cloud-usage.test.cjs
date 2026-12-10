const test = require('node:test');
const assert = require('node:assert/strict');
const { describe } = require('../web/cloud-usage.js');

test('unknown usage is never displayed as zero', () => {
  for (const tokens of [null, undefined, NaN, -1]) {
    assert.equal(describe(tokens, 5000).label, 'Unknown');
  }
});

test('the label and fill show remaining allowance', () => {
  assert.equal(describe(1000, 5000).label, '80% left');
  assert.equal(describe(1000, 5000).fill, 80);
  assert.equal(describe(0, 5000).label, '100% left');
  assert.equal(describe(25, 5000).label, '99.5% left');
  assert.equal(describe(1250, 5000).label, '75% left');
});

test('exhausted and exceeded allowances never become negative remaining usage', () => {
  assert.equal(describe(5000, 5000).label, '0% left');
  assert.equal(describe(6000, 5000).label, '0% left');
  assert.equal(describe(6000, 5000).fill, 0);
});

test('zero or invalid budgets do not produce infinity or a false percentage', () => {
  assert.equal(describe(0, 0).label, '0% left');
  assert.equal(describe(2, 0).label, '0% left');
  assert.equal(describe(2, NaN).label, 'Set limit');
  assert.equal(describe(2, -100).label, 'Set limit');
});

test("history deduplicates by run id, counts billed retry aggregates once, and preserves unknowns", () => {
  const { summarizeHistory } = require("../web/cloud-usage.js");
  const first = { id:"a", status:"completed", mode:"live", created_at:"2026-12-09T17:00:00Z",
    metrics:{ cloud_calls:4, cloud_tokens:120, cloud_cost_usd:.01 } };
  const partial = { id:"b", mode:"live", status:"failed", created_at:"2026-12-08T17:00:00Z",
    metrics:{ cloud_calls:1, cloud_tokens:null, cloud_tokens_known:25, cloud_cost_usd:null } };
  const res = summarizeHistory([first, first, partial, { ...first, id:"demo", mode:"demo" },
    { ...first, id:"queued", status:"running" }]);
  assert.equal(res.runCount,2);
  assert.equal(res.knownTokens,145);
  assert.equal(res.cloudCalls,5);
  assert.equal(res.unknownTokenRuns,1);
  assert.equal(res.unknownCostRuns,1);
  assert.equal(res.estimatedUSD,.01);
  assert.deepEqual(res.days.map(d=>[d.day,d.knownTokens]),[['2026-12-09',120],['2026-12-08',25]]);
});

test("calendar filters include the inclusive UTC window, not stale, future, or undated runs", () => {
  const { summarizeHistory } = require("../web/cloud-usage.js");
  const now = Date.parse("2026-12-09T00:05:00Z");
  const run = (id, created_at, metrics = {}) => ({ id, created_at, metrics, mode: "live", status: "completed" });
  const all = [
    run("today", "2026-12-09T00:01:00Z", { cloud_calls: 2, cloud_tokens: 54, cloud_cost_usd: 0 }),
    run("boundary", "2026-12-04T00:59:00+01:00", { cloud_calls: 1 }),
    run("outside", "2026-12-02T23:59:59Z"),
    run("future", "2026-12-10T00:00:00Z"),
    run("undated", "bad date"),
  ];
  const weekly = summarizeHistory([...all, all[0]], { days: 7, now });
  assert.deepEqual(weekly.range, { start: "2026-12-03", end: "2026-12-09" });
  assert.equal(weekly.runCount, 2);
  assert.equal(weekly.cloudCalls, 3);
  assert.equal(weekly.unknownTokenRuns, 1);
  assert.equal(weekly.unknownDateRuns, 1);
  assert.deepEqual(weekly.days.map(d => d.day), ["2026-12-09", "2026-12-03"]);
  assert.equal(summarizeHistory(all, { days: 30, now }).runCount, 3);
  assert.equal(summarizeHistory(all).runCount, 5);
});

test("CSV contains UTC day aggregates and uncertainty, never raw run records", () => {
  const { summarizeHistory, reportCSV } = require("../web/cloud-usage.js");
  const summary = summarizeHistory([
    { id: "run1", goal: "Private prompt", status: "partial", created_at: "2026-12-08T01:00Z",
      metrics: { cloud_calls: 1, cloud_tokens: null, cloud_tokens_known: 42 } },
    { id: "run2", goal: "=PRIVATE()", status: "completed", created_at: "2026-12-07T01:00Z",
      metrics: { cloud_calls: 0, cloud_tokens: 0, cloud_cost_usd: 0 } },
    { id: "no-date", goal: "must not export", status: "completed" },
  ]);
  const csv = reportCSV(summary);
  assert.match(csv, /2026-12-08,1,42,1,1,0,,1/);
  assert.match(csv, /2026-12-07,1,0,0,0,0,0,0/);
  assert.doesNotMatch(csv, /Private|PRIVATE|must not|run1|no-date/);
});

test("provider totals retain only eligible attempts and keep missing directions separate", () => {
  const { summarizeProviders } = require("../web/cloud-usage.js");
  const now = Date.parse("2026-12-09T00:05:00Z");
  const step = (provider, input_tokens, output_tokens, status = "ok", tier = "cloud") =>
    ({ provider, input_tokens, output_tokens, status, tier, prompt: "don't extract me" });
  const one = { id: "a", created_at: "2026-12-09T00:00Z", mode: "live", status: "failed", metrics: { cloud_calls: 4 },
    steps: [step("openrouter", 0, 3), step("openrouter", 7, null, "failed"),
      step("groq", null, null, "rejected"), step("unknown-secret", 2, 3),
      step("openrouter", 99, 99, "skipped"), step("ollama", 99, 99, "ok", "local")] };
  const second = { ...one, id: "b", steps: null, metrics: { cloud_calls: 1 } };
  const summary = summarizeProviders([one, one, second, { ...one, id: "old", created_at: "2026-12-02" },
      { ...one, id: "undated", created_at: "invalid" }, { ...one, id: "demo", mode: "demo" },
      { ...one, id: "private", private: true }, { ...one, id: "attachment", mode: "document" }],
    { now, providers: ["openrouter", "groq"] });
  assert.deepEqual(summary.providers, [
    { id: "openrouter", calls: 2, input: 7, output: 3, missingInput: 0, missingOutput: 1 },
    { id: "groq", calls: 1, input: 0, output: 0, missingInput: 1, missingOutput: 1 },
  ]);
  assert.equal(summary.unattributed, 2);
  assert.equal(summary.undated, 1);
  assert.doesNotMatch(JSON.stringify(summary), /extract|secret/);
});
