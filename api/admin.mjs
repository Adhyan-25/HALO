const ACCESS_COOKIE = "__Host-halo-access";
const PROVIDERS = [
  ["openai", "OPENAI_API_KEY"], ["anthropic", "ANTHROPIC_API_KEY"],
  ["gemini", "GEMINI_API_KEY"], ["groq", "GROQ_API_KEY"], ["openrouter", "OPENROUTER_API_KEY"],
];
const AUTH_REQUIRED = "Sign in to HALO to continue.";
const ADMIN_REQUIRED = "This account does not have HALO admin access.";
const UNAVAILABLE = "HALO admin tools are unavailable.";
const DEMO_SCENARIOS = ["no-connected-model routing", "free-cloud onboarding with mocked metadata", "sign-up and login with mocked identities", "per-user credential isolation"];

function allowedOrigin(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" && !url.username && !url.password && url.pathname === "/" && !url.search && !url.hash
      ? url.origin : null;
  } catch { return null; }
}

function settings(request, env) {
  const origin = new URL(request.url).origin;
  const origins = (env.HALO_AUTH_ORIGINS || "").split(",").map(value => allowedOrigin(value.trim()));
  const url = allowedOrigin(env.SUPABASE_URL || "");
  const publishable = env.SUPABASE_PUBLISHABLE_KEY || "";
  const secret = env.SUPABASE_SECRET_KEY || "";
  let validPublishable = publishable.startsWith("sb_publishable_");
  let validSecret = secret.startsWith("sb_secret_");
  try { validPublishable ||= JSON.parse(Buffer.from(publishable.split(".")[1], "base64url").toString()).role === "anon"; } catch {}
  try { validSecret ||= JSON.parse(Buffer.from(secret.split(".")[1], "base64url").toString()).role === "service_role"; } catch {}
  return url && origins.includes(origin) && validPublishable && validSecret ? { url, origin, publishable, secret } : null;
}

function cookie(request) {
  const pair = (request.headers.get("cookie") || "").split(";").map(value => value.trim()).find(value => value.startsWith(ACCESS_COOKIE + "="));
  try {
    const token = decodeURIComponent(pair?.slice(ACCESS_COOKIE.length + 1) || "");
    return /^[\w.~-]{1,3700}$/.test(token) ? token : "";
  } catch { return ""; }
}

async function requestJson(fetcher, url, options) {
  const response = await fetcher(url, { ...options, redirect: "error", signal: AbortSignal.timeout(8000) });
  if (!response.ok) throw new Error("Upstream request failed.");
  return response.json();
}

async function userCount(config, fetcher) {
  let page = 1;
  let total = 0;
  while (page <= 100) {
    const data = await requestJson(fetcher,
      `${config.url}/auth/v1/admin/users?page=${page}&per_page=1000`,
      { headers: { apikey: config.secret, Authorization: `Bearer ${config.secret}` } });
    if (!Array.isArray(data?.users) || data.users.length > 1000) throw new Error("Invalid user page.");
    total += data.users.length;
    if (data.users.length < 1000) return total;
    page += 1;
  }
  throw new Error("User count exceeds the safe aggregation limit.");
}

async function auditRows(config, fetcher) {
  const query = new URLSearchParams({ select: "id,action,actor_user_id,target_user_id,details,created_at", order: "created_at.desc", limit: "50" });
  const rows = await requestJson(fetcher, `${config.url}/rest/v1/halo_admin_audit?${query}`, {
    headers: { apikey: config.secret, Authorization: `Bearer ${config.secret}` },
  });
  if (!Array.isArray(rows)) throw new Error("Invalid audit page.");
  const allowed = new Set(["owner_bootstrapped", "owner_revoked", "admin_role_granted", "admin_role_revoked", "metadata_updated"]);
  return rows.slice(0, 50).flatMap(row => {
    if (!allowed.has(row?.action)) return [];
    const details = {};
    if (["admin", "owner"].includes(row?.details?.role)) details.role = row.details.role;
    return [{
      id: Number.isSafeInteger(row.id) ? row.id : null,
      action: row.action,
      actor_user_id: typeof row.actor_user_id === "string" ? row.actor_user_id : null,
      target_user_id: typeof row.target_user_id === "string" ? row.target_user_id : null,
      details,
      created_at: typeof row.created_at === "string" ? row.created_at : null,
    }];
  });
}

export function createAdminHandler({ env = process.env, fetcher = (...args) => fetch(...args) } = {}) {
  const requests = new Map();
  return async function handle(request) {
    const headers = { "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer" };
    const send = (payload, status = 200) => Response.json(payload, { status, headers });
    const config = settings(request, env);
    if (!config) return send({ state: "unavailable" }, 503);
    const url = new URL(request.url);
    if (!url.pathname.endsWith("/admin")) return send({ error: "Unknown route." }, 404);
    if (request.method !== "GET" && request.method !== "POST") return send({ error: "Use GET or POST." }, 405);
    if (request.method === "POST" && request.headers.get("origin") !== config.origin) return send({ error: "Open HALO from its approved origin." }, 403);
    const access = cookie(request);
    if (!access) return send({ error: AUTH_REQUIRED }, 401);
    try {
      const user = await requestJson(fetcher, `${config.url}/auth/v1/user`, {
        headers: { apikey: config.publishable, Authorization: `Bearer ${access}` },
      });
      if (typeof user?.id !== "string" || !/^[0-9a-f-]{36}$/i.test(user.id) || !user.email_confirmed_at || user.is_anonymous === true) {
        return send({ error: AUTH_REQUIRED }, 401);
      }
      const roleQuery = new URLSearchParams({ select: "role", user_id: `eq.${user.id}`, role: "in.(admin,owner)", limit: "1" });
      const roles = await requestJson(fetcher, `${config.url}/rest/v1/halo_user_roles?${roleQuery}`, {
        headers: { apikey: config.secret, Authorization: `Bearer ${config.secret}` },
      });
      if (!Array.isArray(roles) || !roles.some(row => row.role === "admin" || row.role === "owner")) return send({ error: ADMIN_REQUIRED }, 403);
      const bucket = requests.get(user.id) || { start: Date.now(), count: 0 };
      if (Date.now() - bucket.start > 60_000) { bucket.start = Date.now(); bucket.count = 0; }
      bucket.count += 1;
      requests.set(user.id, bucket);
      if (bucket.count > 120) return send({ error: "Admin request limit reached. Try again shortly." }, 429);

      if (request.method === "POST") {
        const body = await request.json().catch(() => null);
        if (!body || body.action !== "demo-test" || Object.keys(body).length !== 1) return send({ error: "Only the isolated demo test is available here." }, 400);
        return send({ mode: "demo", live_inference: false, scenarios: DEMO_SCENARIOS });
      }

      if (url.searchParams.get("capability") === "nav") return send({ can_admin: true });

      const [count, audit] = await Promise.all([userCount(config, fetcher), auditRows(config, fetcher)]);
      return send({
        user_count: count,
        providers: PROVIDERS.map(([provider, key]) => ({ provider, state: env[key] ? "configured" : "not_configured", source: "server_configuration_only" })),
        model_catalogue: { available: true, source: "existing_public_catalogue", editable_here: false },
        subscriptions: { available: false, reason: "HALO does not store subscription metadata." },
        metadata_management: { available: false, reason: "No HALO-owned catalogue or subscription records exist to manage." },
        audit,
      });
    } catch {
      return send({ error: UNAVAILABLE }, 503);
    }
  };
}

const handle = createAdminHandler();
export const GET = handle;
export const POST = handle;
