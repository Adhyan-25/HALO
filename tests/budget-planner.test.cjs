const test = require("node:test");
const assert = require("node:assert/strict");
const { planMonthly } = require("../web/why-halo.js");

const input = { budget: 5, currency:"USD", days:30, requests:10, inputTokens:1000, outputTokens:100, inputRate:2, outputRate:8, cachedPercent:0, retryPercent:0 };

test("separates full cloud and capped hybrid capacity", () => {
  const result = planMonthly({ ...input, localLimit: 90, freeLimit: 80 });
  assert.equal(result.workload, 300);
  assert.equal(result.hybrid.local, 90);
  assert.equal(result.hybrid.free, 80);
  assert.equal(result.hybrid.paid, 130);
  assert.equal(result.hybrid.scheduled, 300);
  assert.ok(Math.abs(result.hybrid.cost - .364) < 1e-8);
});
test("charges explicitly cached input and expected billed retries", () => {
  const result = planMonthly({ ...input, budget: 20, currency:"INR", fx:80, cachedPercent:50, cacheRate: .5, retryPercent:25 });
  assert.ok(Math.abs(result.paidUnit - .205) < 1e-8);
  assert.equal(result.cloud.scheduled, 97);
  assert.equal(result.hybrid, null);
});
test("blank or invalid prices never become zero or feasible", () => {
  assert.throws(() => planMonthly({ ...input, inputRate:"" }), /input rate is required/i);
  assert.throws(() => planMonthly({ ...input, currency:"INR" }), /exchange rate is required/i);
  assert.throws(() => planMonthly({ ...input, cachedPercent:10 }), /cached input rate is required/i);
  assert.throws(() => planMonthly({ ...input, budget:-1 }), /budget/i);
});
test("honors explicitly zero rates, zero limits, and whole requests", () => {
  const r = planMonthly({ ...input, budget:0, inputRate:0, outputRate:0, localLimit:0, freeLimit:10 });
  assert.equal(r.cloud.scheduled, 300);
  assert.equal(r.hybrid.paid, 290);
  assert.equal(r.hybrid.cost, 0);
});
