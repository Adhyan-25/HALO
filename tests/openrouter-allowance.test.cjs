"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");

const origin = "https://halo.example";
const key = "EXPLICIT_TEST_KEY";
const payload = { action: "check_openrouter_allowance", api_key: key };
function request(body, from = origin) {
  return new Request(origin + "/api/relay", {
    method: "POST", headers: { "content-type": "application/json", origin: from }, body: JSON.stringify(body),
  });
}
const expectedUnavailable = {
  state: "unavailable", limit: null, limit_remaining: null, limit_reset: null, free_model_daily_requests: null,
};

test("explicit OpenRouter allowance only reads current-key metadata and returns allowed fields", async t => {
  const { POST } = await import("../api/relay.mjs");
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    calls.push([url, options]);
    return Response.json({ data: { limit: 12.5, limit_remaining: 0, limit_reset: "weekly",
      free_model_daily_requests: { limit: 50, remaining: 0, used: 50, private: "ignored" },
      label: "secret", organization_id: "secret" } });
  });
  const r = await POST(request(payload));
  assert.equal(r.status, 200);
  assert.equal(r.headers.get("cache-control"), "no-store");
  assert.deepEqual(await r.json(), { state: "available", limit: 12.5, limit_remaining: 0, limit_reset: "weekly",
    free_model_daily_requests: { limit: 50, remaining: 0, used: 50 } });
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "https://openrouter.ai/api/v1/key");
  assert.equal(calls[0][1].headers.authorization, "Bearer " + key);
  assert.equal(calls[0][1].redirect, "error");
  assert.equal(calls[0][1].method ?? "GET", "GET");
});

test("allowance preserves unknowns and never returns provider error text", async t => {
  const { POST } = await import("../api/relay.mjs");
  let fixture = Response.json({ data: { limit: "0", limit_remaining: -1, limit_reset: "unknown",
    free_model_daily_requests: { limit: 50, remaining: true, used: 1.5 } } });
  t.mock.method(globalThis, "fetch", async () => fixture);
  assert.deepEqual(await (await POST(request(payload))).json(), {
    ...expectedUnavailable, state: "available", free_model_daily_requests: { limit: 50, remaining: null, used: null },
  });
  fixture = Response.json({ error: "private upstream body" }, { status: 401 });
  assert.deepEqual(await (await POST(request(payload))).json(), { ...expectedUnavailable, state: "rejected" });
  fixture = Response.json({ data: { is_management_key: true, limit: 5 } });
  assert.deepEqual(await (await POST(request(payload))).json(), { ...expectedUnavailable, state: "rejected" });
  fixture = Response.json({ error: "private upstream body" }, { status: 429 });
  assert.deepEqual(await (await POST(request(payload))).json(), expectedUnavailable);
});

test("allowance rejects unrelated fields, invalid keys and cross-origin requests before network", async t => {
  const { POST } = await import("../api/relay.mjs");
  const fetch = t.mock.method(globalThis, "fetch", async () => { assert.fail("Unexpected outbound request"); });
  assert.equal((await POST(request({ ...payload, prompt: "Do not send" }))).status, 400);
  assert.equal((await POST(request({ ...payload, api_key: "" }))).status, 400);
  assert.equal((await POST(request(payload, "https://example.org"))).status, 403);
  assert.equal(fetch.mock.callCount(), 0);
});
