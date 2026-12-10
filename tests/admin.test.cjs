const test = require("node:test");
const assert = require("node:assert/strict");

const origin = "https://halo.example";
const owner = "00000000-0000-4000-8000-000000000001";
const member = "00000000-0000-4000-8000-000000000002";
const admin = "00000000-0000-4000-8000-000000000003";
const env = {
  HALO_AUTH_ORIGINS: origin,
  SUPABASE_URL: "https://supabase.example",
  SUPABASE_PUBLISHABLE_KEY: "sb_publishable_test",
  SUPABASE_SECRET_KEY: "sb_secret_test",
  OPENAI_API_KEY: "server-test-key-never-return",
};

function mockService() {
  const calls = [];
  const fetcher = async (url, options = {}) => {
    const parsed = new URL(url);
    calls.push({ url: parsed, options });
    if (parsed.pathname === "/auth/v1/user") {
      const token = options.headers?.Authorization?.replace(/^Bearer /, "");
      const id = token === "owner-session" ? owner : token === "member-session" ? member : token === "admin-session" ? admin : null;
      return Response.json(id ? { id, email_confirmed_at: "verified", is_anonymous: false, user_metadata: { role: "owner" } } : {}, { status: id ? 200 : 401 });
    }
    if (parsed.pathname === "/rest/v1/halo_user_roles") {
      const id = parsed.searchParams.get("user_id")?.slice(3);
      return Response.json(id === owner ? [{ role: "owner" }] : id === admin ? [{ role: "admin" }] : []);
    }
    if (parsed.pathname === "/rest/v1/halo_admin_audit") return Response.json([
      { id: 1, action: "owner_bootstrapped", actor_user_id: owner, target_user_id: owner, details: { note: "safe" }, created_at: "2026-12-08T00:00:00Z", provider_api_key: "leak", prompt: "private" },
    ]);
    if (parsed.pathname === "/auth/v1/admin/users") return Response.json({ users: [{ id: "a", email: "private@example.com" }, { id: "b" }] });
    if (parsed.pathname === "/api.openai.com/v1/chat/completions") throw new Error("admin dashboard must not call inference");
    throw new Error(`Unexpected URL ${parsed.origin}${parsed.pathname}`);
  };
  return { fetcher, calls };
}

function request(method = "GET", token = "", body) {
  const headers = new Headers({ origin });
  if (token) headers.set("cookie", `__Host-halo-access=${token}`);
  if (body !== undefined) headers.set("content-type", "application/json");
  return new Request(origin + "/api/admin", { method, headers, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
}

test("anonymous visitors and regular accounts are denied regardless of editable metadata", async () => {
  const { createAdminHandler } = await import("../api/admin.mjs");
  const service = mockService();
  const handler = createAdminHandler({ env, fetcher: service.fetcher });
  assert.equal((await handler(request())).status, 401);
  assert.equal((await handler(request("GET", "member-session"))).status, 403);
  assert.equal(service.calls.some(call => call.url.pathname === "/auth/v1/admin/users"), false);
});

test("nav capability allows only verified admin or owner without loading dashboard data", async () => {
  const { createAdminHandler } = await import("../api/admin.mjs");
  const service = mockService();
  const handler = createAdminHandler({ env, fetcher: service.fetcher });
  const probe = token => handler(new Request(origin + "/api/admin?capability=nav", {
    headers: token ? { cookie: `__Host-halo-access=${token}` } : {},
  }));
  for (const [token, code] of [["", 401], ["expired-session", 503], ["member-session", 403]]) {
    assert.equal((await probe(token)).status, code);
  }
  for (const token of ["owner-session", "admin-session"]) {
    const response = await probe(token);
    assert.equal(response.status, 200);
    assert.equal(response.headers.get("Cache-Control"), "private, no-store");
    assert.deepEqual(await response.json(), { can_admin: true });
  }
  assert.equal(service.calls.some(call => call.url.pathname.includes("/admin/users") ||
                                        call.url.pathname.includes("halo_admin_audit")), false);
});

test("owner dashboard returns only aggregate counts and sanitized audit/provider metadata", async () => {
  const { createAdminHandler } = await import("../api/admin.mjs");
  const service = mockService();
  const handler = createAdminHandler({ env, fetcher: service.fetcher });
  const response = await handler(request("GET", "owner-session"));
  assert.equal(response.status, 200);
  const payload = await response.text();
  assert.match(payload, /"user_count":2/);
  assert.match(payload, /"provider":"openai","state":"configured"/);
  assert.doesNotMatch(payload, /private@example\.com|server-test-key-never-return|provider_api_key|private/);
  assert.match(payload, /"action":"owner_bootstrapped"/);
});

test("safe demo test mode is available to the owner and never calls a model", async () => {
  const { createAdminHandler } = await import("../api/admin.mjs");
  const service = mockService();
  const handler = createAdminHandler({ env, fetcher: service.fetcher });
  const response = await handler(request("POST", "owner-session", { action: "demo-test" }));
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { mode: "demo", live_inference: false, scenarios: ["no-connected-model routing", "free-cloud onboarding with mocked metadata", "sign-up and login with mocked identities", "per-user credential isolation"] });
  assert.equal(service.calls.some(call => call.url.hostname === "api.openai.com"), false);
});

test("owner bootstrap selects only a verified existing account and never creates a password or user", async () => {
  const { bootstrapOwner } = await import("../scripts/admin-owner.mjs");
  const calls = [];
  const fetcher = async (url, options = {}) => {
    const parsed = new URL(url);
    calls.push({ path: parsed.pathname, options });
    if (parsed.pathname === "/auth/v1/admin/users") return Response.json({ users: [
      { id: member, email: "owner@example.com", email_confirmed_at: "verified" },
    ] });
    if (parsed.pathname === "/rest/v1/rpc/halo_bootstrap_first_owner") return Response.json(null);
    throw new Error("Unexpected request");
  };
  assert.deepEqual(await bootstrapOwner("owner@example.com", { env: { SUPABASE_URL: env.SUPABASE_URL, SUPABASE_SECRET_KEY: env.SUPABASE_SECRET_KEY }, fetcher }), { action: "owner_bootstrapped" });
  assert.deepEqual(calls.map(call => call.path), ["/auth/v1/admin/users", "/rest/v1/rpc/halo_bootstrap_first_owner"]);
  assert.doesNotMatch(calls[1].options.body, /password|email|metadata/i);
  assert.deepEqual(JSON.parse(calls[1].options.body), { target: member });
});

test("owner bootstrap refuses to promote unverified email identities", async () => {
  const { bootstrapOwner } = await import("../scripts/admin-owner.mjs");
  const fetcher = async () => Response.json({ users: [{ id: member, email: "owner@example.com", email_confirmed_at: null }] });
  await assert.rejects(bootstrapOwner("owner@example.com", { env: { SUPABASE_URL: env.SUPABASE_URL, SUPABASE_SECRET_KEY: env.SUPABASE_SECRET_KEY }, fetcher }), /verified email/);
});
