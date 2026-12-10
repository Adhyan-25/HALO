import { createCipheriv, createDecipheriv, randomBytes } from "node:crypto";

const ACCESS_COOKIE = "__Host-halo-access";
const MAX_BODY = 4096;
const PROVIDERS = new Set(["anthropic", "gemini", "groq", "openai", "openrouter"]);
const AUTH_REQUIRED = "Sign in to manage account connections.";
const VAULT_UNAVAILABLE = "HALO account connections are unavailable on this deployment.";
const relayUseBuckets = new Map();

class VaultError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function safeOrigin(value) {
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" || url.username || url.password || url.pathname !== "/" || url.search || url.hash) return null;
    return url.origin;
  } catch {
    return null;
  }
}

function serviceKeyAllowed(key) {
  if (key?.startsWith("sb_secret_")) return true;
  try {
    return JSON.parse(Buffer.from(key.split(".")[1], "base64url").toString()).role === "service_role";
  } catch {
    return false;
  }
}

function parseKeyring(env) {
  try {
    const keys = JSON.parse(env.HALO_VAULT_KEYS || "{}");
    const activeVersion = Number(env.HALO_VAULT_ACTIVE_VERSION);
    const decoded = new Map();
    for (const [version, encoded] of Object.entries(keys)) {
      if (!/^\d{1,6}$/.test(version) || typeof encoded !== "string") return null;
      const key = Buffer.from(encoded, "base64");
      if (key.length !== 32 || key.toString("base64") !== encoded) return null;
      decoded.set(Number(version), key);
    }
    if (!Number.isSafeInteger(activeVersion) || !decoded.has(activeVersion)) return null;
    return { activeVersion, keys: decoded };
  } catch {
    return null;
  }
}

function configuration(request, env) {
  const requestOrigin = new URL(request.url).origin;
  const origins = (env.HALO_AUTH_ORIGINS || "").split(",").map(item => safeOrigin(item.trim()));
  const url = safeOrigin(env.SUPABASE_URL);
  const publishable = env.SUPABASE_PUBLISHABLE_KEY || "";
  const secret = env.SUPABASE_SECRET_KEY || "";
  const keyring = parseKeyring(env);
  const publishableOkay = publishable.startsWith("sb_publishable_") || (() => {
    try { return JSON.parse(Buffer.from(publishable.split(".")[1], "base64url").toString()).role === "anon"; }
    catch { return false; }
  })();
  if (!url || !origins.includes(requestOrigin) || !publishableOkay || !serviceKeyAllowed(secret) || !keyring) return null;
  return { url, requestOrigin, publishable, secret, keyring };
}

function readCookie(request, name) {
  const pair = (request.headers.get("cookie") || "").split(";").map(item => item.trim()).find(item => item.startsWith(name + "="));
  try {
    const value = decodeURIComponent(pair?.slice(name.length + 1) || "");
    return /^[\w.~-]{1,3700}$/.test(value) ? value : "";
  } catch {
    return "";
  }
}

function baseHeaders() {
  return new Headers({
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
  });
}

function encryptRecord({ key, version, userId, provider, secret }) {
  const actualKey = Buffer.isBuffer(key) ? key : Buffer.from(String(key || ""), "base64");
  if (actualKey.length !== 32) throw new VaultError(503, VAULT_UNAVAILABLE);
  const nonce = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", actualKey, nonce);
  cipher.setAAD(Buffer.from(`halo-provider-key:v1:${userId}:${provider}`, "utf8"));
  const ciphertext = Buffer.concat([cipher.update(secret, "utf8"), cipher.final()]);
  return {
    nonce: nonce.toString("base64"),
    ciphertext: ciphertext.toString("base64"),
    auth_tag: cipher.getAuthTag().toString("base64"),
    key_version: version,
  };
}

function openProviderKey({ keyring, userId, provider, record }) {
  const key = keyring?.keys?.get(Number(record?.key_version));
  if (!key || record.user_id !== userId || record.provider !== provider) throw new VaultError(503, VAULT_UNAVAILABLE);
  try {
    const nonce = Buffer.from(record.nonce, "base64");
    const ciphertext = Buffer.from(record.ciphertext, "base64");
    const tag = Buffer.from(record.auth_tag, "base64");
    if (nonce.length !== 12 || tag.length !== 16 || ciphertext.length < 8 || ciphertext.length > 2048) throw new Error();
    const decipher = createDecipheriv("aes-256-gcm", key, nonce);
    decipher.setAAD(Buffer.from(`halo-provider-key:v1:${userId}:${provider}`, "utf8"));
    decipher.setAuthTag(tag);
    return Buffer.concat([decipher.update(ciphertext), decipher.final()]).toString("utf8");
  } catch {
    throw new VaultError(503, VAULT_UNAVAILABLE);
  }
}

async function supabaseFetch(fetcher, url, options) {
  return fetcher(url, { ...options, redirect: "error", signal: AbortSignal.timeout(8000) });
}

async function verifiedIdentity(request, config, fetcher, access = readCookie(request, ACCESS_COOKIE)) {
  if (!access) return null;
  const response = await supabaseFetch(fetcher, `${config.url}/auth/v1/user`, {
    headers: { apikey: config.publishable, Authorization: `Bearer ${access}` },
  });
  if (!response.ok) return null;
  const user = await response.json().catch(() => null);
  const id = typeof user?.id === "string" ? user.id : "";
  if (!/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id) ||
      !user.email_confirmed_at || user.is_anonymous === true) return null;
  return { id, access, email: typeof user.email === "string" ? user.email : "" };
}

async function confirmCopyPassword(request, config, identity, password, fetcher, cleanupFetcher) {
  const denied = "Could not confirm your account password. The key was not copied.";
  if (typeof password !== "string" || !password || Buffer.byteLength(password, "utf8") > 72)
    throw new VaultError(400, "Enter your HALO account password.");
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(identity.email) || identity.email.length > 254)
    throw new VaultError(403, denied);

  // Ask Auth to verify this password now. Never issue or store a copy grant or the
  // temporary Auth tokens, and never accept an email/user ID supplied by the browser.
  const reauth = await supabaseFetch(fetcher, `${config.url}/auth/v1/token?grant_type=password`, {
    method: "POST",
    headers: { apikey: config.publishable, "Content-Type": "application/json" },
    body: JSON.stringify({ email: identity.email, password }),
  });
  if (reauth.status === 429) throw new VaultError(429, "Too many attempts. Wait and try again.");
  if (reauth.status >= 500) throw new VaultError(503, VAULT_UNAVAILABLE);
  if (!reauth.ok) throw new VaultError(403, denied);
  const fresh = await reauth.json().catch(() => null);
  const access = fresh?.access_token;
  if (typeof access !== "string" || !/^[\w.~-]{1,3700}$/.test(access) || access === identity.access)
    throw new VaultError(503, VAULT_UNAVAILABLE);
  try {
    const confirmed = await verifiedIdentity(request, config, fetcher, access);
    if (confirmed?.id !== identity.id) throw new VaultError(403, denied);
    const enrollment = await supabaseFetch(fetcher, `${config.url}/auth/v1/admin/users/${identity.id}/factors`, {
      headers: { apikey: config.secret, Authorization: `Bearer ${config.secret}` },
    });
    const factors = enrollment.ok ? await enrollment.json().catch(() => null) : null;
    if (!Array.isArray(factors)) throw new VaultError(503, VAULT_UNAVAILABLE);
    if (factors.length) throw new VaultError(403, "Key copying is unavailable when account MFA is enrolled.");
  } finally {
    const closed = await supabaseFetch(cleanupFetcher, `${config.url}/auth/v1/logout?scope=local`, {
      method: "POST", headers: { apikey: config.publishable, Authorization: `Bearer ${access}` },
    });
    if (!closed.ok) throw new VaultError(503, VAULT_UNAVAILABLE);
  }
}

async function readConnection(config, identity, provider, fetcher, { includeCiphertext = false } = {}) {
  const fields = includeCiphertext
    ? "user_id,provider,nonce,ciphertext,auth_tag,key_version,masked_hint"
    : "provider,masked_hint,key_version,created_at";
  const query = new URLSearchParams({
    select: fields,
    user_id: `eq.${identity.id}`,
    provider: `eq.${provider}`,
    limit: "1",
  });
  const response = await supabaseFetch(fetcher, `${config.url}/rest/v1/halo_provider_connections?${query}`, {
    headers: { apikey: config.secret, Authorization: `Bearer ${config.secret}` },
  });
  if (!response.ok) throw new VaultError(503, VAULT_UNAVAILABLE);
  const rows = await response.json().catch(() => null);
  if (!Array.isArray(rows)) throw new VaultError(503, VAULT_UNAVAILABLE);
  return rows[0] || null;
}

async function resolveIdentityAndConfig(request, env, fetcher) {
  const config = configuration(request, env);
  if (!config) throw new VaultError(503, VAULT_UNAVAILABLE);
  const identity = await verifiedIdentity(request, config, fetcher);
  if (!identity) throw new VaultError(401, AUTH_REQUIRED);
  return { config, identity };
}

export async function resolveVaultCredential(request, provider, { env = process.env, fetcher = (...args) => fetch(...args) } = {}) {
  if (!PROVIDERS.has(provider)) return null;
  const { config, identity } = await resolveIdentityAndConfig(request, env, fetcher);
  const bucketKey = `${identity.id}:${provider}`;
  const now = Date.now();
  const bucket = relayUseBuckets.get(bucketKey) || { start: now, count: 0 };
  if (now - bucket.start >= 60_000) { bucket.start = now; bucket.count = 0; }
  bucket.count += 1;
  relayUseBuckets.set(bucketKey, bucket);
  if (bucket.count > 30) throw new VaultError(429, "Saved connection rate limit reached. Try again shortly.");
  const row = await readConnection(config, identity, provider, fetcher, { includeCiphertext: true });
  if (!row) return null;
  return openProviderKey({ keyring: config.keyring, userId: identity.id, provider, record: row });
}

async function readBody(request) {
  if (!/^application\/json(?:\s*;|$)/i.test(request.headers.get("content-type") || "") ||
      Number(request.headers.get("content-length")) > MAX_BODY || !request.body) throw new VaultError(400, "Invalid vault request.");
  const reader = request.body.getReader();
  let text = "";
  let size = 0;
  try {
    const decoder = new TextDecoder("utf-8", { fatal: true });
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_BODY) {
        await reader.cancel();
        throw new VaultError(413, "The vault request is too large.");
      }
      text += decoder.decode(value, { stream: true });
    }
    const body = JSON.parse(text + decoder.decode());
    if (!body || typeof body !== "object" || Array.isArray(body)) throw new Error();
    return body;
  } catch (error) {
    if (error instanceof VaultError) throw error;
    throw new VaultError(400, "Invalid vault request.");
  } finally {
    reader.releaseLock();
  }
}

function providerFrom(value) {
  if (typeof value !== "string" || !PROVIDERS.has(value)) throw new VaultError(400, "Choose a supported provider.");
  return value;
}

function metadata(row) {
  if (!row) return null;
  const hint = typeof row.masked_hint === "string" && /^[a-f0-9]{4}$/i.test(row.masked_hint) ? row.masked_hint : "••••";
  return { provider: row.provider, masked: `••••${hint === "••••" ? "" : hint}`, key_version: Number(row.key_version) };
}

export function createVaultHandler({ env = process.env, fetcher = (...args) => fetch(...args) } = {}) {
  const mutationBuckets = new Map();
  return async function handle(request) {
    const started = Date.now();
    const headers = baseHeaders();
    const send = (body, status = 200) => Response.json(body, { status, headers });
    const config = configuration(request, env);
    if (!config) return send({ state: "unavailable" }, 503);
    if (!new URL(request.url).pathname.endsWith("/vault")) return send({ error: "Unknown route." }, 404);
    if (request.method !== "GET" && request.method !== "POST" && request.method !== "DELETE") return send({ error: "Use GET, POST, or DELETE." }, 405);
    if (request.method !== "GET" && request.headers.get("origin") !== config.requestOrigin) return send({ error: "Open HALO from the account page." }, 403);
    try {
      const identity = await verifiedIdentity(request, config, fetcher);
      if (!identity) throw new VaultError(401, AUTH_REQUIRED);
      if (request.method !== "GET") {
        const now = Date.now();
        const bucket = mutationBuckets.get(identity.id) || { start: now, count: 0 };
        if (now - bucket.start >= 60_000) { bucket.start = now; bucket.count = 0; }
        bucket.count += 1;
        mutationBuckets.set(identity.id, bucket);
        if (bucket.count > 12) throw new VaultError(429, "Connection update limit reached. Try again shortly.");
      }
      if (request.method === "GET") {
        const query = new URLSearchParams({ select: "provider,masked_hint,key_version,created_at", user_id: `eq.${identity.id}`, order: "provider.asc" });
        const response = await supabaseFetch(fetcher, `${config.url}/rest/v1/halo_provider_connections?${query}`, {
          headers: { apikey: config.secret, Authorization: `Bearer ${config.secret}` },
        });
        if (!response.ok) throw new VaultError(503, VAULT_UNAVAILABLE);
        const rows = await response.json().catch(() => null);
        if (!Array.isArray(rows)) throw new VaultError(503, VAULT_UNAVAILABLE);
        return send({ connections: rows.map(metadata) });
      }
      const body = await readBody(request);
      if (request.method === "POST") {
        if (body.action === "copy" && env.HALO_ENABLE_PROVIDER_KEY_COPY === "true") {
          const site = request.headers.get("sec-fetch-site");
          if (site && site !== "same-origin") throw new VaultError(403, "Open HALO from the account page.");
          if (Object.keys(body).some(name => !["action", "provider", "password"].includes(name)))
            throw new VaultError(400, "Invalid vault action.");
          const provider = providerFrom(body.provider);
          // Stay below the function's 15-second limit and reserve time to revoke
          // a temporary password session even if a subsequent check times out.
          const limited = deadline => (url, options) => {
            const remaining = deadline - Date.now();
            if (remaining <= 0) throw new VaultError(503, VAULT_UNAVAILABLE);
            return fetcher(url, { ...options, signal: AbortSignal.any([options.signal, AbortSignal.timeout(remaining)]) });
          };
          const copyFetcher = limited(started + 10_000);
          const cleanupFetcher = limited(started + 13_000);
          await confirmCopyPassword(request, config, identity, body.password, copyFetcher, cleanupFetcher);
          const row = await readConnection(config, identity, provider, limited(started + 13_000), { includeCiphertext: true });
          if (!row) throw new VaultError(404, "No saved key for this connection.");
          return send({ api_key: openProviderKey({ keyring: config.keyring, userId: identity.id, provider, record: row }) });
        }
        if (Object.keys(body).some(name => !["action", "provider", "api_key"].includes(name)) || body.action !== "save") throw new VaultError(400, "Invalid vault action.");
        const provider = providerFrom(body.provider);
        const apiKey = body.api_key;
        if (typeof apiKey !== "string" || apiKey.length < 8 || apiKey.length > 2048 || /[\r\n\0]/.test(apiKey) || !/^[!-~]+$/.test(apiKey)) {
          throw new VaultError(400, "Enter a valid provider key.");
        }
        const sealed = sealProviderKey({
          key: config.keyring.keys.get(config.keyring.activeVersion), version: config.keyring.activeVersion,
          userId: identity.id, provider, secret: apiKey,
        });
        const row = {
          user_id: identity.id,
          provider,
          nonce: sealed.nonce,
          ciphertext: sealed.ciphertext,
          auth_tag: sealed.auth_tag,
          key_version: sealed.key_version,
          masked_hint: apiKey.slice(-4).toLowerCase(),
        };
        const upsert = await supabaseFetch(fetcher, `${config.url}/rest/v1/halo_provider_connections?on_conflict=user_id%2Cprovider`, {
          method: "POST",
          headers: { apikey: config.secret, Authorization: `Bearer ${config.secret}`, "Content-Type": "application/json", Prefer: "resolution=merge-duplicates,return=minimal" },
          body: JSON.stringify(row),
        });
        if (!upsert.ok) throw new VaultError(503, VAULT_UNAVAILABLE);
        return send({ connection: metadata(row) });
      }
      if (Object.keys(body).some(name => name !== "provider")) throw new VaultError(400, "Invalid vault action.");
      const provider = providerFrom(body.provider);
      const query = new URLSearchParams({ user_id: `eq.${identity.id}`, provider: `eq.${provider}` });
      const removed = await supabaseFetch(fetcher, `${config.url}/rest/v1/halo_provider_connections?${query}`, {
        method: "DELETE", headers: { apikey: config.secret, Authorization: `Bearer ${config.secret}` },
      });
      if (!removed.ok) throw new VaultError(503, VAULT_UNAVAILABLE);
      return send({ removed: true, provider });
    } catch (error) {
      if (error instanceof VaultError) return send({ error: error.message }, error.status);
      return send({ error: VAULT_UNAVAILABLE }, 503);
    }
  };
}

export const sealProviderKey = encryptRecord;

const handle = createVaultHandler();
export const GET = handle;
export const POST = handle;
export const DELETE = handle;
