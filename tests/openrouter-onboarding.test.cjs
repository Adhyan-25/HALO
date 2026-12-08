const test = require("node:test");
const assert = require("node:assert/strict");

const model = "fixture/model:free";
const prices = { prompt: "0", completion: "0", request: "0", input_cache_read: "0", input_cache_write: "0" };
const row = { id: model, pricing: prices, architecture: { input_modalities: ["text"], output_modalities: ["text"] } };
const body = { provider: "openrouter", model, prompt: "Mock prompt", api_key: "fixture-key", strict_zero_cost: true };

async function post(input) {
  const { POST } = await import("../api/relay.mjs");
  return POST(new Request("https://halo.example/api/relay", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(input)
  }));
}

test("key validation only requests key metadata and only returns state", async t => {
  const mock = t.mock.method(global, "fetch", async (url, options) => {
    assert.equal(url, "https://openrouter.ai/api/v1/key");
    assert.equal(options.headers.authorization, "Bearer fixture-key");
    assert.equal(options.redirect, "error");
    assert.equal(options.body, undefined);
    return Response.json({ data: { is_free_tier: true, label: "private label", limit_remaining: 12 } });
  });
  const request = { action: "validate_openrouter_key", api_key: "fixture-key" };
  assert.deepEqual(await (await post(request)).json(), { state: "validated" });
  mock.mock.mockImplementation(async () => new Response(null, { status: 401 }));
  assert.deepEqual(await (await post(request)).json(), { state: "rejected" });
  mock.mock.mockImplementation(async () => { throw new Error("offline"); });
  assert.deepEqual(await (await post(request)).json(), { state: "unavailable" });
  assert.equal(mock.mock.callCount(), 3);
});

test("strict mode rejects other providers, aliases, add-ons and unknown prices before inference", async t => {
  const mock = t.mock.method(global, "fetch", async (url, options) => {
    assert.equal(url, "https://openrouter.ai/api/v1/models");
    assert.equal(options.headers.authorization, undefined);
    return Response.json({ data: [{ ...row, pricing: { ...prices, request: "0.001" } }] });
  });
  for (const change of [{ provider: "groq" }, { model: "~fixture/model:free" }, { models: ["paid/model"] }, { plugins: [{ id: "web" }] }]) {
    assert.equal((await post({ ...body, ...change })).status, 400);
  }
  assert.equal(mock.mock.callCount(), 0);
  assert.equal((await post(body)).status, 400);
  mock.mock.mockImplementation(async () => Response.json({ data: [{ ...row, pricing: { prompt: "0", completion: "0" } }] }));
  assert.equal((await post(body)).status, 400);
  assert.equal(mock.mock.callCount(), 2);
});

test("verified specific models and Auto Free send a single guarded text request", async t => {
  const models = [];
  const mock = t.mock.method(global, "fetch", async (url, options) => {
    if (url.endsWith("/models")) return Response.json({ data: [row] });
    assert.equal(url, "https://openrouter.ai/api/v1/chat/completions");
    const sent = JSON.parse(options.body);
    models.push(sent.model);
    assert.equal(sent.provider.allow_fallbacks, false);
    assert.ok(Object.values(sent.provider.max_price).every(value => value === 0));
    assert.ok(sent.plugins.some(plugin => plugin.id === "web" && plugin.enabled === false));
    assert.equal(sent.tools, undefined);
    assert.equal(sent.models, undefined);
    return Response.json({ choices: [], usage: { prompt_tokens: 7, completion_tokens: 2 } });
  });
  assert.equal((await (await post(body)).json()).input_tokens, 7);
  assert.equal((await post({ ...body, model: "openrouter/free", strict_zero_cost: false })).status, 200);
  assert.deepEqual(models, [model, "openrouter/free"]);
  assert.equal(mock.mock.callCount(), 3);
});
