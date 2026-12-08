const test = require("node:test");
const assert = require("node:assert/strict");
const { createProviderKeyStore } = require("../web/provider-key-store.js");

function storage(values = {}) {
  const entries = new Map(Object.entries(values));
  return {
    entries,
    getItem: key => entries.get(key) ?? null,
    setItem: (key, value) => entries.set(key, String(value)),
    removeItem: key => entries.delete(key),
  };
}

test("legacy plaintext keys move only into memory and are removed from both browser stores", () => {
  const local = storage({ "relay.provider.key.openrouter": "fake-openrouter-test-1234", "relay.provider.key.openai": "fake-openai-test-5678" });
  const session = storage({ "relay.provider.key.groq": "fake-groq-test-9999", "relay.provider.key.openrouter": "session-openrouter-test" });
  const keys = createProviderKeyStore({ localStorage: local, sessionStorage: session });
  assert.equal(keys.get("openrouter"), "session-openrouter-test");
  assert.equal(keys.get("openai"), "fake-openai-test-5678");
  assert.equal(keys.get("groq"), "fake-groq-test-9999");
  for (const provider of ["openrouter", "openai", "groq"]) {
    assert.equal(local.getItem(`relay.provider.key.${provider}`), null);
    assert.equal(session.getItem(`relay.provider.key.${provider}`), null);
  }
  assert.deepEqual(new Set(keys.legacyProviders()), new Set(["openrouter", "openai", "groq"]));
});

test("new connections remain memory-only and can be replaced or forgotten", () => {
  const local = storage();
  const session = storage();
  const keys = createProviderKeyStore({ localStorage: local, sessionStorage: session });
  keys.set("openrouter", "fake-new-test-key");
  assert.equal(keys.get("openrouter"), "fake-new-test-key");
  assert.equal(local.entries.size, 0);
  assert.equal(session.entries.size, 0);
  keys.set("openrouter", "fake-replaced-test-key");
  assert.equal(keys.get("openrouter"), "fake-replaced-test-key");
  keys.remove("openrouter");
  assert.equal(keys.get("openrouter"), "");
});

test("unknown providers never create stored credentials", () => {
  const keys = createProviderKeyStore({ localStorage: storage(), sessionStorage: storage() });
  assert.equal(keys.set("other", "fake-secret"), false);
  assert.equal(keys.get("other"), "");
});
