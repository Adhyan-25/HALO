const test = require("node:test");
const assert = require("node:assert/strict");
const { randomBytes } = require("node:crypto");

const origin = "https://halo.example";
const id = "00000000-0000-4000-8000-000000000001";
const otherId = "00000000-0000-4000-8000-000000000002";
const email = "member@example.invalid";
const password = randomBytes(20).toString("hex");
const code = randomBytes(4).readUInt32BE() % 100000000;
const otp = String(code).padStart(8, "0");
const env = {
  HALO_AUTH_ORIGINS: origin,
  SUPABASE_URL: "https://supabase.example",
  SUPABASE_PUBLISHABLE_KEY: "sb_publishable_" + randomBytes(16).toString("hex"),
  SUPABASE_SECRET_KEY: "sb_secret_" + randomBytes(16).toString("hex"),
};
const user = { id, email, email_confirmed_at: "2026-12-08T00:00:00Z", is_anonymous: false };
const session = { user, access_token: "mock.access", refresh_token: "mock-refresh", expires_in: 900, token_type: "bearer" };
const cookies = "__Host-halo-access=mock.access; __Host-halo-refresh=mock-refresh";
const json = (data, status = 200) => Response.json(data, { status });
const noContent = () => new Response(null, { status: 204 });

async function setup(routes = {}, options = {}) {
  const calls = [];
  const { createAccountHandler } = await import("../api/account.mjs");
  const handle = createAccountHandler({
    env: options.env ?? env,
    fetcher(url, init) {
      const target = new URL(url);
      const call = {
        target,
        path: target.pathname,
        method: init.method,
        body: init.body ? JSON.parse(init.body) : undefined,
        headers: new Headers(init.headers),
      };
      calls.push(call);
      const route = routes[call.path];
      return Promise.resolve(route ? route(call) : json({ message: "Unmatched test route" }, 500));
    }
  });
  const get = () => handle(new Request(origin + "/api/account"));
  const post = (body, options = {}) => handle(new Request(origin + "/api/account", {
    method: "POST",
    headers: {
      Origin: options.origin === undefined ? origin : options.origin,
      "Content-Type": "application/json",
      ...(options.cookie ? { Cookie: options.cookie } : {}),
    },
    body: JSON.stringify(body),
  }));
  return { get, post, calls };
}

test("missing config stays guest and untrusted origins cannot send auth requests", async () => {
  const disabled = await setup({}, { env: {} });
  assert.deepEqual(await (await disabled.get()).json(), { state: "unavailable" });
  assert.equal((await disabled.post({ action: "sign-in", email, password })).status, 503);
  const { post, calls } = await setup();
  for (const requestOrigin of ["https://elsewhere.example", "null", ""]) {
    assert.equal((await post({ action: "logout" }, { origin: requestOrigin, cookie: cookies })).status, 403);
  }
  assert.deepEqual(calls, []);
});

test("registration and resend use a fixed return URL and email verification does not create a browser session", async () => {
  const { post, calls } = await setup({
    "/auth/v1/signup": () => json({ id, email }),
    "/auth/v1/resend": () => json({}),
    "/auth/v1/verify": () => json(session),
    "/auth/v1/logout": noContent,
  });
  const registered = await post({ action: "sign-up", email, password, redirect: "https://elsewhere.example" });
  assert.equal(registered.status, 200);
  assert.equal(registered.headers.has("set-cookie"), false);
  const resent = await post({ action: "resend", email });
  assert.equal(resent.status, 200);
  assert.equal(calls[0].target.searchParams.get("redirect_to"), origin + "/account");
  assert.equal(calls[1].target.searchParams.get("redirect_to"), origin + "/account");
  const verified = await post({ action: "verify", email, code: otp });
  assert.equal(verified.status, 200);
  assert.equal(verified.headers.has("set-cookie"), false);
  assert.equal(calls[2].body.type, "signup");
  assert.equal(calls[3].target.searchParams.get("scope"), "local");
});

test("sign-in validates the upstream user and stores secrets only in secure host cookies", async () => {
  const { post, calls } = await setup({
    "/auth/v1/token": () => json(session),
    "/auth/v1/user": () => json(user),
    "/rest/v1/halo_profiles": () => json([{ display_name: "Member" }]),
  });
  const response = await post({ action: "sign-in", email, password });
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("cache-control"), "private, no-store");
  assert.equal(response.headers.getSetCookie().length, 2);
  for (const cookie of response.headers.getSetCookie()) assert.match(cookie, /Path=\/; HttpOnly; Secure; SameSite=Strict/);
  assert.deepEqual(await response.json(), {
    state: "signed-in", account: { email, display_name: "Member" }, can_delete: true, provider_key_sync: false,
  });
  assert.equal(calls[1].headers.get("authorization"), "Bearer " + session.access_token);
  assert.equal(calls[2].target.searchParams.get("user_id"), "eq." + id);
});

test("unverified users and denied credentials do not get a session and provider messages stay private", async () => {
  const unconfirmed = await setup({
    "/auth/v1/token": () => json(session),
    "/auth/v1/user": () => json({ ...user, email_confirmed_at: null }),
  });
  const incorrect = await setup({
    "/auth/v1/token": () => json({ code: "invalid_credentials", message: email }, 400),
  });
  for (const fixture of [unconfirmed, incorrect]) {
    const result = await fixture.post({ action: "sign-in", email, password });
    assert.equal(result.status, 401);
    assert.equal(result.headers.has("set-cookie"), false);
    assert.equal((await result.text()).includes(email), false);
  }
});

test("expired access refreshes and verifies the renewed token, and revoked refresh clears cookies", async () => {
  const refreshed = await setup({
    "/auth/v1/user": call => call.headers.get("authorization") === "Bearer mock.access"
      ? json(user) : json({ code: "bad_jwt" }, 401),
    "/auth/v1/token": () => json(session),
    "/rest/v1/halo_profiles": () => json([]),
  });
  const result = await refreshed.post({ action: "session" }, { cookie: cookies.replace("mock.access", "expired.access") });
  assert.equal(result.status, 200);
  assert.equal((await result.json()).state, "signed-in");
  assert.equal(refreshed.calls[1].target.searchParams.get("grant_type"), "refresh_token");
  assert.equal(refreshed.calls[2].path, "/auth/v1/user");
  assert.equal(result.headers.getSetCookie().length, 2);

  const revoked = await setup({
    "/auth/v1/token": () => json({ code: "refresh_token_not_found" }, 400),
  });
  const denied = await revoked.post({ action: "save-profile", display_name: "Guest" },
    { cookie: "__Host-halo-refresh=revoked" });
  assert.equal(denied.status, 401);
  assert.equal(denied.headers.getSetCookie().length, 2);
  assert.ok(denied.headers.getSetCookie().every(cookie => cookie.endsWith("Max-Age=0")));
  assert.deepEqual(revoked.calls.map(call => call.path), ["/auth/v1/token"]);
});

test("password reset requires a recovery code and revokes sessions without issuing one to the browser", async () => {
  const { post, calls } = await setup({
    "/auth/v1/recover": () => json({}),
    "/auth/v1/verify": call => call.body.token === otp ? json(session) : json({ code: "otp_expired" }, 403),
    "/auth/v1/user": () => json(user),
    "/auth/v1/logout": noContent,
  });
  assert.equal((await post({ action: "request-reset", email })).status, 200);
  const expiredCode = String((code + 1) % 100000000).padStart(8, "0");
  assert.equal((await post({ action: "reset", email, code: expiredCode, password })).status, 400);
  assert.deepEqual(calls.map(call => call.path), ["/auth/v1/recover", "/auth/v1/verify"]);
  const reset = await post({ action: "reset", email, code: otp, password }, { cookie: cookies });
  assert.equal(reset.status, 200);
  assert.equal(calls[2].body.type, "recovery");
  assert.equal(calls[3].method, "PUT");
  assert.equal(calls[4].target.searchParams.get("scope"), "global");
  assert.ok(reset.headers.getSetCookie().every(cookie => cookie.endsWith("Max-Age=0")));
});

test("profile changes use only verified identity and the user's token", async () => {
  const { post, calls } = await setup({
    "/auth/v1/user": () => json(user),
    "/rest/v1/halo_profiles": () => json({ display_name: "Member" }),
  });
  assert.equal((await post({ action: "save-profile", user_id: otherId, display_name: "Member" })).status, 401);
  assert.equal(calls.length, 0);
  const updated = await post({ action: "save-profile", user_id: otherId, display_name: "Member" }, { cookie: cookies });
  assert.equal(updated.status, 200);
  assert.deepEqual(calls[1].body, { user_id: id, display_name: "Member" });
  assert.equal(calls[1].headers.get("authorization"), "Bearer " + session.access_token);
  assert.equal(calls[1].headers.get("apikey"), env.SUPABASE_PUBLISHABLE_KEY);
});

test("logout revokes the current session and deletion requires password reauthentication for the same user", async () => {
  const { post, calls } = await setup({
    "/auth/v1/user": () => json(user),
    "/auth/v1/logout": noContent,
    "/auth/v1/token": () => json(session),
    ["/auth/v1/admin/users/" + id]: () => json(user),
  });
  const options = { cookie: cookies };
  const logout = await post({ action: "logout" }, options);
  assert.equal(logout.status, 200);
  assert.equal(calls[1].target.searchParams.get("scope"), "local");
  assert.ok(logout.headers.getSetCookie().every(cookie => cookie.endsWith("Max-Age=0")));
  assert.equal((await post({ action: "delete", confirmation: "wrong", password }, options)).status, 400);
  assert.equal(calls.filter(call => call.method === "DELETE").length, 0);
  const deletion = await post({ action: "delete", confirmation: "DELETE", password, user_id: otherId }, options);
  assert.equal(deletion.status, 200);
  const admin = calls.at(-1);
  assert.equal(admin.path, "/auth/v1/admin/users/" + id);
  assert.equal(admin.method, "DELETE");
  assert.equal(admin.headers.get("apikey"), env.SUPABASE_SECRET_KEY);
  assert.ok(deletion.headers.getSetCookie().every(cookie => cookie.endsWith("Max-Age=0")));
});

test("Supabase rate limits surface safely without vendor detail", async () => {
  const { post } = await setup({
    "/auth/v1/token": () => json({ code: "over_request_rate_limit", message: email }, 429),
  });
  const response = await post({ action: "sign-in", email, password });
  assert.equal(response.status, 429);
  assert.doesNotMatch(await response.text(), /example\.invalid/);
});

test("Account only advertises key copy with explicit enablement and a usable vault", async () => {
  const routes = {
    "/auth/v1/user": () => json(user),
    "/rest/v1/halo_profiles": () => json([{ display_name: "Member" }]),
  };
  const vault = { HALO_VAULT_KEYS: JSON.stringify({ 1: randomBytes(32).toString("base64") }),
    HALO_VAULT_ACTIVE_VERSION: "1" };
  for (const [config, visible] of [
    [{ ...env, ...vault }, false],
    [{ ...env, HALO_ENABLE_PROVIDER_KEY_COPY: "true" }, false],
    [{ ...env, ...vault, HALO_ENABLE_PROVIDER_KEY_COPY: "true" }, true],
  ]) {
    const { post } = await setup(routes, { env: config });
    const reply = await post({ action: "session" }, { cookie: cookies });
    assert.equal(reply.status, 200);
    assert.equal(Boolean((await reply.json()).provider_key_copy), visible);
  }
});
