const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../web/routing-preferences.js");

const groq = { provider: "groq", model: "openai/gpt-oss-20b", prompt: "Fixture", api_key: "fixture-key" };
async function post(body) {
  const { POST } = await import("../api/relay.mjs");
  return POST(new Request("https://halo.example/api/relay", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
  }));
}

test("workbench offers only explicit levels for the exact supported Groq models", () => {
  for (const model of ["openai/gpt-oss-20b", "openai/gpt-oss-120b"])
    assert.deepEqual(H.adapterEfforts("groq", model), ["low", "medium", "high"]);
  assert.deepEqual(H.adapterEfforts("openrouter", groq.model), []);
  assert.deepEqual(H.adapterEfforts("groq", groq.model + "-alias"), []);
  assert.equal(H.clean({ effort: "high" }).effort, "high");
  assert.equal(H.clean({ effort: "max" }).effort, "default");
});

test("hosted relay forwards all three Groq GPT-OSS effort overrides and preserves the legacy default", async t => {
  const sent = [];
  t.mock.method(global, "fetch", async (url, options) => {
    assert.equal(url, "https://api.groq.com/openai/v1/chat/completions");
    sent.push(JSON.parse(options.body));
    return Response.json({ choices: [] });
  });
  for (const model of ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]) {
    for (const effort of ["low", "medium", "high"]) {
      assert.equal((await post({ ...groq, model, reasoning_effort: effort })).status, 200);
      assert.equal(sent.at(-1).reasoning_effort, effort);
    }
  }
  assert.equal((await post(groq)).status, 200);
  assert.equal(sent.at(-1).reasoning_effort, "low");
});

test("hosted relay fails before upstream for unsupported or Strict Zero Cost overrides", async t => {
  const hook = t.mock.method(global, "fetch", async () => Response.json({ choices: [] }));
  for (const change of [{ provider: "openrouter" }, { model: "openai/gpt-oss-20b-alias" },
    { reasoning_effort: "max" }, { reasoning_effort: "default" }, { reasoning_effort: null },
    { reasoning_effort: [] }, { strict_zero_cost: true }]) {
    assert.equal((await post({ ...groq, reasoning_effort: "high", ...change })).status, 400);
  }
  assert.equal(hook.mock.callCount(), 0);
});
