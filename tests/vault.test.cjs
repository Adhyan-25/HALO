const test = require("node:test");
const assert = require("node:assert/strict");
const { randomBytes } = require("node:crypto");

const origin = "https://halo.example";
const userA = "00000000-0000-4000-8000-000000000001";
const userB = "00000000-0000-4000-8000-000000000002";
const keyA = "OPENROUTER_TEST_KEY_NOT_REAL_1234";
const keyB = "OPENROUTER_TEST_KEY_NOT_REAL_9876";
const env = {
  HALO_AUTH_ORIGINS: origin,
  SUPABASE_URL: "https://supabase.example",
  SUPABASE_PUBLISHABLE_KEY: "sb_publishable_test",
  SUPABASE_SECRET_KEY: "sb_secret_test",
  HALO_VAULT_KEYS: JSON.stringify({ "1": randomBytes(32).toString("base64"), "2": randomBytes(32).toString("base64") }),
  HALO_VAULT_ACTIVE_VERSION: "2",
};

function service() {
  const users = new Map([["alice-session", userA], ["bob-session", userB]]);
  const rows = new Map();
  const dbCalls = [];
  const fetcher = async (url, options = {}) => {
    const parsed = new URL(url);
    if (parsed.pathname === "/auth/v1/user") {
      const userId = users.get((options.headers?.Authorization || "").replace(/^Bearer /, ""));
      return Response.json(userId ? { id: userId, email_confirmed_at: "verified", is_anonymous: false } : {}, { status: userId ? 200 : 401 });
    }
    if (parsed.pathname === "/rest/v1/halo_provider_connections") {
      dbCalls.push({ method: options.method || "GET", headers: options.headers || {}, body: options.body || "", search: parsed.searchParams.toString() });
      const owner = parsed.searchParams.get("user_id")?.slice(3);
      const provider = parsed.searchParams.get("provider")?.slice(3);
      const mapKey = `${owner}:${provider}`;
      if (options.method === "POST") {
        const row = JSON.parse(options.body);
        rows.set(`${row.user_id}:${row.provider}`, row);
        return new Response(null, { status: 204 });
      }
      if (options.method === "DELETE") {
        rows.delete(mapKey);
        return new Response(null, { status: 204 });
      }
      return Response.json([...rows.values()].filter(row => row.user_id === owner && (!provider || row.provider === provider)));
    }
    throw new Error(`Unexpected mocked URL: ${parsed.origin}${parsed.pathname}`);
  };
  return { fetcher, rows, dbCalls };
}

function request(path, { method = "GET", token, body, originHeader = origin } = {}) {
  const headers = new Headers();
  if (originHeader) headers.set("origin", originHeader);
  if (token) headers.set("cookie", `__Host-halo-access=${token}`);
  if (body !== undefined) {
    headers.set("content-type", "application/json");
    return new Request(origin + path, { method, headers, body: JSON.stringify(body) });
  }
  return new Request(origin + path, { method, headers });
}

test("vault is unavailable unless Supabase and both server-only vault secrets exist", async () => {
  const { createVaultHandler } = await import("../api/vault.mjs");
  const handler = createVaultHandler({ env: { ...env, HALO_VAULT_KEYS: "", SUPABASE_SECRET_KEY: "" } });
  const response = await handler(request("/api/vault"));
  assert.equal(response.status, 503);
  assert.deepEqual(await response.json(), { state: "unavailable" });
});

test("unauthenticated and forged-owner requests cannot read or mutate vault data", async () => {
  const { createVaultHandler } = await import("../api/vault.mjs");
  const mock = service();
  const handler = createVaultHandler({ env, fetcher: mock.fetcher });
  assert.equal((await handler(request("/api/vault"))).status, 401);
  const response = await handler(request("/api/vault", { method: "POST", token: "alice-session", body: {
    action: "save", provider: "openrouter", api_key: keyA, user_id: userB,
  } }));
  assert.equal(response.status, 400);
  assert.equal(mock.dbCalls.length, 0);
});

test("saved key is encrypted at rest and list exposes only masked metadata", async () => {
  const { createVaultHandler } = await import("../api/vault.mjs");
  const mock = service();
  const handler = createVaultHandler({ env, fetcher: mock.fetcher });
  const saved = await handler(request("/api/vault", { method: "POST", token: "alice-session", body: {
    action: "save", provider: "openrouter", api_key: keyA,
  } }));
  assert.equal(saved.status, 200);
  const result = await saved.json();
  assert.deepEqual(result.connection, { provider: "openrouter", masked: "••••1234", key_version: 2 });
  const row = mock.rows.get(`${userA}:openrouter`);
  assert.ok(row.ciphertext);
  assert.doesNotMatch(JSON.stringify(row), /OPENROUTER_TEST_KEY_NOT_REAL_1234/);
  assert.equal(row.user_id, userA);
  assert.equal(row.key_version, 2);

  const listed = await handler(request("/api/vault", { token: "alice-session" }));
  assert.deepEqual(await listed.json(), { connections: [result.connection] });
  assert.doesNotMatch(await listed.text().catch(() => ""), /OPENROUTER_TEST_KEY_NOT_REAL_1234/);
});

test("replace and delete stay scoped to the verified account", async () => {
  const { createVaultHandler } = await import("../api/vault.mjs");
  const mock = service();
  const handler = createVaultHandler({ env, fetcher: mock.fetcher });
  await handler(request("/api/vault", { method: "POST", token: "alice-session", body: { action: "save", provider: "openrouter", api_key: keyA } }));
  await handler(request("/api/vault", { method: "POST", token: "bob-session", body: { action: "save", provider: "openrouter", api_key: keyB } }));
  await handler(request("/api/vault", { method: "POST", token: "alice-session", body: { action: "save", provider: "openrouter", api_key: "OPENROUTER_REPLACED_TEST_3333" } }));
  assert.equal(mock.rows.size, 2);
  const removed = await handler(request("/api/vault", { method: "DELETE", token: "alice-session", body: { provider: "openrouter" } }));
  assert.equal(removed.status, 200);
  assert.equal(mock.rows.has(`${userA}:openrouter`), false);
  assert.equal(mock.rows.has(`${userB}:openrouter`), true);
});

test("provider resolution decrypts only for the verified owner and supports old key versions", async () => {
  const { createVaultHandler, resolveVaultCredential, sealProviderKey } = await import("../api/vault.mjs");
  const oldKey = randomBytes(32).toString("base64");
  const mock = service();
  const legacy = sealProviderKey({ key: oldKey, version: 1, userId: userA, provider: "openrouter", secret: keyA });
  mock.rows.set(`${userA}:openrouter`, { user_id: userA, provider: "openrouter", ...legacy, key_version: 1, masked_hint: "1234" });
  const resolved = await resolveVaultCredential(request("/api/vault", { token: "alice-session" }), "openrouter", {
    env: { ...env, HALO_VAULT_KEYS: JSON.stringify({ "1": oldKey, "2": JSON.parse(env.HALO_VAULT_KEYS)["2"] }) },
    fetcher: mock.fetcher,
  });
  assert.equal(resolved, keyA);
  const handler = createVaultHandler({ env, fetcher: mock.fetcher });
  const other = await resolveVaultCredential(request("/api/vault", { token: "bob-session" }), "openrouter", { env, fetcher: mock.fetcher });
  assert.equal(other, null);
  assert.equal((await handler(request("/api/vault", { token: "bob-session" }))).status, 200);
});

test("CSRF, provider allowlist, body limits, and tampered ciphertext fail closed", async () => {
  const { createVaultHandler, resolveVaultCredential, sealProviderKey } = await import("../api/vault.mjs");
  const mock = service();
  const handler = createVaultHandler({ env, fetcher: mock.fetcher });
  assert.equal((await handler(request("/api/vault", { method: "POST", token: "alice-session", originHeader: "https://evil.example", body: {
    action: "save", provider: "openrouter", api_key: keyA,
  } }))).status, 403);
  assert.equal((await handler(request("/api/vault", { method: "POST", token: "alice-session", body: {
    action: "save", provider: "untrusted", api_key: keyA,
  } }))).status, 400);
  const encrypted = sealProviderKey({ key: Buffer.from(JSON.parse(env.HALO_VAULT_KEYS)["2"], "base64"), version: 2,
    userId: userA, provider: "openrouter", secret: keyA });
  mock.rows.set(`${userA}:openrouter`, { user_id: userA, provider: "openrouter", ...encrypted, key_version: 2 });
  mock.rows.get(`${userA}:openrouter`).auth_tag = "tampered";
  await assert.rejects(resolveVaultCredential(request("/api/vault", { token: "alice-session" }), "openrouter", { env, fetcher: mock.fetcher }));
});

test("vault mutations enforce an authenticated per-user burst limit", async () => {
  const { createVaultHandler } = await import("../api/vault.mjs");
  const mock = service();
  const handler = createVaultHandler({ env, fetcher: mock.fetcher });
  let last;
  for (let attempt = 0; attempt < 13; attempt += 1) {
    last = await handler(request("/api/vault", { method: "POST", token: "alice-session", body: {
      action: "save", provider: "openrouter", api_key: keyA,
    } }));
  }
  assert.equal(last.status, 429);
});

test("relay forwards a saved key only for the authenticated owner and never returns it", async () => {
  const { sealProviderKey } = await import("../api/vault.mjs");
  const { POST } = await import("../api/relay.mjs");
  const old = { fetch: globalThis.fetch, env: { ...process.env } };
  const mock = service();
  const sealed = sealProviderKey({ key: Buffer.from(JSON.parse(env.HALO_VAULT_KEYS)["2"], "base64"), version: 2, userId: userA, provider: "openai", secret: keyA });
  mock.rows.set(`${userA}:openai`, { user_id: userA, provider: "openai", ...sealed, key_version: 2, masked_hint: "1234" });
  Object.assign(process.env, env);
  globalThis.fetch = async (url, options = {}) => {
    const parsed = new URL(url);
    if (parsed.hostname === "supabase.example") return mock.fetcher(url, options);
    if (parsed.hostname === "api.openai.com") {
      assert.equal(options.headers.authorization, `Bearer ${keyA}`);
      return Response.json({ model: "gpt-test", choices: [{ message: { content: '{"ok":true}' } }], usage: { prompt_tokens: 2, completion_tokens: 1 } });
    }
    throw new Error(`Unexpected mocked URL: ${parsed.origin}${parsed.pathname}`);
  };
  try {
    const response = await POST(request("/api/relay", { method: "POST", token: "alice-session", body: {
      provider: "openai", model: "gpt-4o-mini", prompt: "Return JSON.", stage: "ping", max_output_tokens: 32, use_saved_connection: true,
    } }));
    assert.equal(response.status, 200);
    const payload = await response.text();
    assert.match(payload, /"auth_source":"account"/);
    assert.doesNotMatch(payload, /OPENAI_TEST_KEY_NOT_REAL/);
    assert.equal((await POST(request("/api/relay", { method: "POST", token: "bob-session", body: {
      provider: "openai", model: "gpt-4o-mini", prompt: "Return JSON.", stage: "ping", use_saved_connection: true,
    } }))).status, 401);
  } finally {
    globalThis.fetch = old.fetch;
    for (const key of Object.keys(process.env)) if (!(key in old.env)) delete process.env[key];
    Object.assign(process.env, old.env);
  }
});

test("Hi through OpenRouter and Gemini uses only the matching saved connection", async () => {
  const { createVaultHandler } = await import("../api/vault.mjs");
  const { POST } = await import("../api/relay.mjs");
  const mock = service();
  const keys = { openrouter: "SYNTHETIC_OR_SECRET_1234", gemini: "SYNTHETIC_GEMINI_SECRET_9876" };
  const models = { openrouter: "openrouter/free", gemini: "gemini-fixture" };
  const answer = '{"answer":"Hi! How can I help?"}';
  const calls = [];
  const oldFetch = globalThis.fetch;
  const oldEnv = Object.fromEntries(Object.keys(env).map(key => [key, process.env[key]]));

  const vault = createVaultHandler({ env, fetcher: mock.fetcher });
  for (const [provider, api_key] of Object.entries(keys)) {
    const response = await vault(request("/api/vault", {
      method: "POST", token: "alice-session", body: { action: "save", provider, api_key },
    }));
    assert.equal(response.status, 200);
  }

  try {
    Object.assign(process.env, env);
    globalThis.fetch = async (url, options = {}) => {
      const parsed = new URL(url);
      if (parsed.origin === env.SUPABASE_URL) return mock.fetcher(url, options);
      const payload = JSON.parse(options.body);
      assert.equal(options.method, "POST");
      if (parsed.href === "https://openrouter.ai/api/v1/chat/completions") {
        assert.equal(options.headers.authorization, "Bearer " + keys.openrouter);
        assert.equal(options.headers["x-goog-api-key"], undefined);
        assert.equal(payload.model, models.openrouter);
        assert.equal(payload.messages.at(-1).content, "Hi");
        calls.push("openrouter");
        return Response.json({ model: "openrouter-fixture", choices: [{ message: { content: answer } }] });
      }
      if (parsed.href === "https://generativelanguage.googleapis.com/v1beta/models/gemini-fixture:generateContent") {
        assert.equal(options.headers["x-goog-api-key"], keys.gemini);
        assert.equal(options.headers.authorization, undefined);
        assert.equal(payload.contents[0].parts[0].text, "Hi");
        calls.push("gemini");
        return Response.json({ modelVersion: "gemini-fixture",
          candidates: [{ content: { parts: [{ text: answer }] } }],
          usageMetadata: { promptTokenCount: 3, candidatesTokenCount: 6, thoughtsTokenCount: 1 },
        });
      }
      assert.fail("Unexpected synthetic provider endpoint");
    };

    for (const [provider, model] of Object.entries(models)) {
      const body = { provider, model, prompt: "Hi", stage: "solve",
        max_output_tokens: 32, use_saved_connection: true, strict_zero_cost: provider === "openrouter" };
      const result = await POST(request("/api/relay", { method: "POST", token: "alice-session", body }));
      assert.equal(result.status, 200);
      const response = await result.json();
      assert.equal(response.text, answer);
      assert.equal(response.auth_source, "account");
      assert.doesNotMatch(JSON.stringify(response), /SYNTHETIC_.*_SECRET/);
      if (provider === "gemini") assert.equal(response.output_tokens, 7);

      const denied = await POST(request("/api/relay", { method: "POST", token: "bob-session", body }));
      assert.equal(denied.status, 401);
      assert.equal((await denied.json()).code, "KEY_REQUIRED");
    }
    assert.deepEqual(calls, ["openrouter", "gemini"]);
  } finally {
    globalThis.fetch = oldFetch;
    for (const [key, value] of Object.entries(oldEnv)) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  }
});

test("copy is off by default and releases only one owned key after fresh password confirmation", async () => {
  const { createVaultHandler } = await import("../api/vault.mjs");
  const mock = service();
  const password = "Synthetic-Password-Only";
  let freshId = userA, factorStatus = null, logoutStatus = 204, attempts = 0, logouts = 0;
  const order = [];
  const fetcher = async (url, options) => {
    const parsed = new URL(url);
    const token = options.headers.Authorization;
    if (parsed.pathname === "/auth/v1/user" && token === "Bearer alice-session")
      return Response.json({ id: userA, email: "alice@example.test", email_confirmed_at: "verified", is_anonymous: false });
    if (parsed.pathname === "/auth/v1/token") {
      order.push("password");
      attempts++;
      assert.equal(parsed.searchParams.get("grant_type"), "password");
      assert.equal(options.method, "POST");
      const body = JSON.parse(options.body);
      assert.equal(body.email, "alice@example.test");
      return body.password === password ? Response.json({ access_token: "temporary-auth-session",
        refresh_token: "unused-temporary-refresh" }) : Response.json({}, { status: 400 });
    }
    if (parsed.pathname === "/auth/v1/user" && token === "Bearer temporary-auth-session") {
      order.push("verified-fresh-owner");
      return Response.json({ id: freshId, email: "alice@example.test", email_confirmed_at: "verified", is_anonymous: false });
    }
    if (parsed.pathname === `/auth/v1/admin/users/${userA}/factors`) {
      order.push("factors");
      assert.equal(options.headers.apikey, env.SUPABASE_SECRET_KEY);
      return Response.json(factorStatus ? [{ status: factorStatus }] : []);
    }
    if (parsed.pathname === "/auth/v1/logout") {
      order.push("revoke-local");
      logouts++;
      assert.equal(parsed.searchParams.get("scope"), "local");
      assert.equal(token, "Bearer temporary-auth-session");
      return new Response(null, { status: logoutStatus });
    }
    if (parsed.pathname === "/rest/v1/halo_provider_connections" && options.method !== "POST") order.push("read-own-connection");
    return mock.fetcher(url, options);
  };
  const make = feature => createVaultHandler({ env: { ...env, HALO_ENABLE_PROVIDER_KEY_COPY: feature }, fetcher });
  const disabled = make(""), enabled = make("true");
  const copy = (handler, extra = {}, overrides = {}) => handler(request("/api/vault", {
    method: "POST", token: "alice-session",
    body: { action: "copy", provider: "openrouter", password, ...extra }, ...overrides,
  }));
  const save = (token, api_key) => enabled(request("/api/vault", { method: "POST", token,
    body: { action: "save", provider: "openrouter", api_key } }));
  assert.equal((await save("alice-session", keyA)).status, 200);
  assert.equal((await save("bob-session", keyB)).status, 200);

  assert.equal((await copy(disabled)).status, 400);
  assert.equal((await copy(enabled, {}, { token: "" })).status, 401);
  assert.equal((await copy(enabled, {}, { originHeader: "https://other.example" })).status, 403);
  assert.equal((await copy(enabled, { user_id: userB })).status, 400);
  assert.equal((await copy(enabled, { email: "bob@example.test" })).status, 400);
  assert.equal((await copy(enabled, { password: "" })).status, 400);
  assert.equal(attempts, 0);
  assert.equal((await copy(enabled, { password: "wrong password" })).status, 403);
  assert.deepEqual(order.splice(0), ["password"]);
  const result = await copy(enabled);
  assert.equal(result.status, 200);
  assert.equal(result.headers.get("Cache-Control"), "private, no-store");
  assert.equal(result.headers.get("Set-Cookie"), null);
  assert.equal(result.headers.get("Access-Control-Allow-Origin"), null);
  assert.deepEqual(await result.json(), { api_key: keyA });
  assert.deepEqual(order.splice(0), ["password", "verified-fresh-owner", "factors", "revoke-local", "read-own-connection"]);
  const read = mock.dbCalls.at(-1);
  assert.equal(new URLSearchParams(read.search).get("user_id"), "eq." + userA);

  freshId = userB;
  assert.equal((await copy(enabled)).status, 403);
  assert.deepEqual(order.splice(0), ["password", "verified-fresh-owner", "revoke-local"]);
  freshId = userA;
  factorStatus = "verified";
  assert.equal((await copy(enabled)).status, 403);
  assert.deepEqual(order.splice(0), ["password", "verified-fresh-owner", "factors", "revoke-local"]);
  factorStatus = null;
  logoutStatus = 503;
  assert.equal((await copy(enabled)).status, 503);
  assert.deepEqual(order.splice(0), ["password", "verified-fresh-owner", "factors", "revoke-local"]);
  logoutStatus = 204;
  mock.rows.delete(`${userA}:openrouter`);
  const missing = await copy(enabled);
  assert.equal(missing.status, 404);
  assert.doesNotMatch(await missing.text(), new RegExp(keyB));
  assert.equal(attempts, 6);
  assert.equal(logouts, 5);
});
