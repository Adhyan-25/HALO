"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {
  TTL_MS, createCatalogue, normalizeSnapshot, priceState, mergeModels, browseModels, validModelId
} = require("../web/model-catalogue.js");

function row(id, pricing = { prompt: "0", completion: "0" }, extra = {}) {
  return {
    id, name: id, created: 1700000000, context_length: 64000,
    architecture: { input_modalities: ["text", "image"], output_modalities: ["text"] },
    endpoints: ["/api/v1/chat/completions"],
    supported_parameters: ["max_tokens", "response_format"],
    top_provider: { context_length: 32000, max_completion_tokens: 4096 },
    pricing, ...extra
  };
}

const snapshot = (...data) => ({data});

test("normalizes exact provider IDs, limits, capabilities, timestamps and USD units", () => {
  const [entry] = normalizeSnapshot(snapshot(row("~team/model:free", {
    prompt: "0.000001", completion: "2e-6", input_cache_read: "0.0000002", input_cache_write: "0",
    request: "0.01"
  })));
  assert.equal(entry.model, "~team/model:free");
  assert.equal(entry.contextTokens, 64000);
  assert.equal(entry.topContextTokens, 32000);
  assert.equal(entry.maxOutputTokens, 4096);
  assert.equal(entry.createdAt, 1700000000000);
  assert.deepEqual(entry.input, ["text", "image"]);
  assert.deepEqual(entry.parameters, ["max_tokens", "response_format"]);
  const {input_cache_read, ...otherPrices} = entry.prices;
  assert.ok(Math.abs(input_cache_read - 0.2) < 1e-12);
  assert.deepEqual(otherPrices, {
    prompt: 1, completion: 2, input_cache_write: 0,
    input_cache_write_1h: null, internal_reasoning: null, request: 0.01
  });
  assert.equal(priceState(entry, "fresh"), "paid");
  assert.equal(validModelId("openai", "ft:model:org::abc"), true);
  assert.equal(validModelId("openai", "~team/model"), false);
});

test("keeps zero token rates distinct from verified free, unknown and paid", () => {
  const zero = { prompt: "0", completion: "0", request: "0", input_cache_read: "0", input_cache_write: "0" };
  const prices = [
    zero, { ...zero, other_fee: "0.1" }, { ...zero, web_search: "bad" },
    { ...zero, overrides: [{ pricing: { prompt: "0.01" } }] },
    { ...zero, overrides: [] }, { prompt: "0", completion: "0" },
    { prompt: "0", completion: null }, { ...zero, request: "1e-1000" }
  ];
  const entries = normalizeSnapshot(snapshot(...prices.map((p, i) => row("team/item" + i, p))));
  assert.deepEqual(entries.map(entry => priceState(entry, "fresh")),
    ["free", "paid", "zero-tokens", "zero-tokens", "free", "zero-tokens", "unknown", "zero-tokens"]);
  assert.equal(priceState(entries[0], "stale"), "unknown");
  assert.equal(priceState(null, "fresh"), "unknown");
});

test("rejects a bad snapshot and filters invalid or incompatible entries", () => {
  assert.throws(() => normalizeSnapshot({data: [null, {id: "../bad"}, {id: "team/not-enough"}]}));
  assert.throws(() => normalizeSnapshot(snapshot(row("team/duplicate"), row("team/duplicate"))));
  const [valid] = normalizeSnapshot(snapshot(row("team/image-only", {}, {
    architecture: { input_modalities: ["image"], output_modalities: ["image"] }
  }), row("team/text", {}, {context_length: -1, created: "yesterday",
    top_provider: {max_completion_tokens: "9000"}})));
  assert.equal(valid.model, "team/text");
  assert.equal(valid.contextTokens, null);
  assert.equal(valid.maxOutputTokens, null);
  assert.equal(valid.createdAt, null);
});

test("uses anonymous metadata GET, TTL, last known good across reloads, and bundled fallback state", async () => {
  let now = 1800000000000;
  let raw;
  let body = JSON.stringify(snapshot(row("team/a")));
  let calls = 0;
  const storage = {getItem: () => raw, setItem: (_key, value) => { raw = value; }};
  const load = () => createCatalogue({
    storage, clock: () => now,
    fetcher: async (url, options) => {
      calls++;
      assert.equal(url, "https://openrouter.ai/api/v1/models");
      assert.equal(options.credentials, "omit");
      assert.ok(options.signal);
      if (body === null) throw new Error("offline");
      return {ok: true, text: async () => body};
    }
  });
  const catalogue = load();
  assert.equal(catalogue.current().status, "bundled");
  assert.equal((await catalogue.refresh()).status, "fresh");
  assert.equal((await load().refresh()).models[0].model, "team/a");
  assert.equal(calls, 1);
  now += TTL_MS;
  body = "{bad json";
  const stale = await load().refresh();
  assert.equal(stale.status, "stale");
  assert.equal(stale.fetchedAt, now - TTL_MS);
  assert.equal(stale.models[0].model, "team/a");
  body = JSON.stringify(snapshot(row("team/b")));
  assert.equal((await load().refresh()).models[0].model, "team/b");
  body = null;
  raw = "bad cache";
  assert.equal((await load().refresh()).status, "bundled");
});

test("merges into existing registry, preserves custom and selected IDs, and browses with no connection", () => {
  const builtin = {id: "ollama:auto", provider: "ollama", label: "Local Ollama", model: "auto", slots: ["primary"]};
  const direct = {id: "openai:team/free", provider: "openai", label: "Direct", model: "team/free", slots: ["primary"]};
  const custom = {id: "openrouter:team/custom", provider: "openrouter", model: "team/custom", custom: true};
  const registry = [builtin, direct, custom];
  const data = normalizeSnapshot(snapshot(row("team/custom"), row("team/free"), row("team/paid", {
    prompt: "0.0001", completion: "0.0001"
  }, { context_length: 200000 })));
  mergeModels(registry, data);
  assert.equal(registry[2], custom);
  assert.equal(custom.catalogue, undefined);
  assert.equal(direct.catalogue, undefined);
  const options = {slot: "primary", filter: "zero-tokens", status: "fresh", query: "free",
    unlocked: () => false, providerName: id => id, sort: "context"};
  assert.deepEqual(browseModels(registry, options).map(m => m.id), ["openrouter:team/free"]);
  assert.deepEqual(browseModels(registry, {...options, filter: "cloud", query: ""}).slice(0, 2).map(m => m.id),
    ["openrouter:team/paid", "openrouter:team/free"]);
  mergeModels(registry, [], ["openrouter:team/free"]);
  assert.equal(registry.some(m => m.id === "openrouter:team/paid"), false);
  assert.equal(registry.find(m => m.id === "openrouter:team/free").catalogue, undefined);
  assert.equal(registry[0], builtin);
});

test("merges a large catalogue with bounded registry lookups and preserves model identity and order", () => {
  let lookups = 0;
  const custom = {provider:"openrouter", model:"team/custom", custom:true,
    get id() { ++lookups; return "openrouter:team/custom"; }};
  const saved = {id:"openrouter:team/saved", provider:"openrouter", model:"team/saved",
    label:"Previously listed", discovered:true, catalogue:{stale:true}};
  const stale = {id:"openrouter:team/old", provider:"openrouter", model:"team/old", discovered:true};
  const registry = [stale, custom, saved];
  const data = normalizeSnapshot(snapshot(row("team/custom"), row("team/old"),
    ...Array.from({length:1998}, (_, i) => row("team/model" + i))));
  mergeModels(registry, data, ["openrouter:team/saved", "openrouter:team/unlisted"]);

  assert.equal(registry[0], stale); // Existing matches are updated in place, not moved.
  assert.equal(registry[1], custom);
  assert.equal(registry[2], saved);
  assert.equal(custom.catalogue, undefined);
  assert.equal(saved.catalogue, undefined);
  assert.equal(stale.catalogue, data[1]);
  assert.equal(registry[3].id, "openrouter:team/model0");
  assert.equal(registry.at(-1).id, "openrouter:team/unlisted");
  assert.equal(registry.length, 2002);
  assert.ok(lookups <= 2, `registry ID looked up ${lookups} times`);
});

test("aborts a stalled catalogue refresh and leaves the bundled list available", async () => {
  const catalogue = createCatalogue({timeout: 5, fetcher: (_url, {signal}) =>
    new Promise((_, reject) => signal.addEventListener("abort", () => reject(signal.reason)))});
  const first = catalogue.refresh();
  assert.equal(catalogue.refresh(true), first);
  assert.deepEqual(await first, {status: "bundled", fetchedAt: null, models: [], failed: true});
});

test("the hosted adapter accepts only OpenRouter tilde aliases", async t => {
  const {POST} = await import("../api/relay.mjs");
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(url, "https://openrouter.ai/api/v1/chat/completions");
    assert.equal(JSON.parse(options.body).model, "~team/model:free");
    return new Response(JSON.stringify({choices: [{message: {content: '{"answer":"Mocked"}'}}]}));
  });
  const request = provider => new Request("http://localhost/api/relay", {method: "POST",
    headers: {"Content-Type": "application/json"}, body: JSON.stringify({
      provider, model: "~team/model:free", prompt: "Answer", api_key: "fixture"
    })});
  assert.equal((await POST(request("openrouter"))).status, 200);
  assert.equal((await POST(request("openai"))).status, 400);
  assert.equal(globalThis.fetch.mock.callCount(), 1);
});
