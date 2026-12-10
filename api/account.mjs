import { createClient } from "@supabase/supabase-js";

const ACCESS = "__Host-halo-access";
const REFRESH = "__Host-halo-refresh";
const REFRESH_AGE = 7 * 24 * 60 * 60;
const MAX_BODY = 8192;
const AUTH_UNAVAILABLE = "HALO accounts are temporarily unavailable. Try again later or continue as a guest.";
const SIGN_IN_REQUIRED = "Sign in to continue.";
const EMAIL_SENT = "If this address can receive a HALO code, check your inbox. Wait before requesting another code.";
const DELETE_CONFIRMATION = "DELETE";

class AccountError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function originOf(value, allowLocal) {
  try {
    const url = new URL(value);
    if (url.username || url.password || url.pathname !== "/" || url.search || url.hash) return null;
    const local = allowLocal && url.protocol === "http:" && ["localhost", "127.0.0.1"].includes(url.hostname);
    return url.protocol === "https:" || local ? url.origin : null;
  } catch {
    return null;
  }
}

function keyRole(key) {
  try {
    return JSON.parse(Buffer.from(key.split(".")[1], "base64url").toString()).role;
  } catch {
    return null;
  }
}

function configuration(request, env) {
  const allowLocal = !env.VERCEL || env.VERCEL_ENV === "development";
  const allowedOrigins = (env.HALO_AUTH_ORIGINS ?? "").split(",").map(value => originOf(value.trim(), allowLocal));
  const requestOrigin = new URL(request.url).origin;
  const url = originOf(env.SUPABASE_URL, allowLocal);
  const publishable = env.SUPABASE_PUBLISHABLE_KEY ?? "";
  const secret = env.SUPABASE_SECRET_KEY ?? "";
  if (!url || !allowedOrigins.includes(requestOrigin) ||
      !(publishable.startsWith("sb_publishable_") || keyRole(publishable) === "anon")) return null;
  const canDelete = secret.startsWith("sb_secret_") || keyRole(secret) === "service_role";
  return { url, publishable, secret: canDelete ? secret : null, requestOrigin };
}

function vaultConfigured(env) {
  try {
    const keys = JSON.parse(env.HALO_VAULT_KEYS || "{}");
    const active = Number(env.HALO_VAULT_ACTIVE_VERSION);
    if (!Number.isSafeInteger(active) || typeof keys !== "object" || !keys || Array.isArray(keys)) return false;
    return Object.entries(keys).some(([version, encoded]) => {
      if (Number(version) !== active || typeof encoded !== "string") return false;
      const bytes = Buffer.from(encoded, "base64");
      return bytes.length === 32 && bytes.toString("base64") === encoded;
    });
  } catch { return false; }
}

function responseHeaders() {
  return new Headers({
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
  });
}

function setCookie(headers, name, value, age) {
  headers.append("Set-Cookie", `${name}=${encodeURIComponent(value)}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${age}`);
}

function clearSession(headers) {
  setCookie(headers, ACCESS, "", 0);
  setCookie(headers, REFRESH, "", 0);
}

function setSession(headers, session) {
  if (typeof session?.access_token !== "string" || typeof session?.refresh_token !== "string" ||
      !Number.isFinite(session.expires_in) || session.expires_in <= 0 ||
      session.access_token.length > 3700 || session.refresh_token.length > 3700) {
    throw new AccountError(503, AUTH_UNAVAILABLE);
  }
  setCookie(headers, ACCESS, session.access_token, Math.floor(Math.min(3600, session.expires_in)));
  setCookie(headers, REFRESH, session.refresh_token, REFRESH_AGE);
}

function readCookie(request, name) {
  const pair = (request.headers.get("cookie") ?? "").split(";")
    .map(value => value.trim()).find(value => value.startsWith(name + "="));
  try {
    const value = decodeURIComponent(pair?.slice(name.length + 1) ?? "");
    return /^[\w.~-]{1,3700}$/.test(value) ? value : "";
  } catch {
    return "";
  }
}

async function readBody(request) {
  if (!/^application\/json(?:\s*;|$)/i.test(request.headers.get("content-type") ?? "")) {
    throw new AccountError(415, "Send a JSON account request.");
  }
  if (!request.body || Number(request.headers.get("content-length")) > MAX_BODY) {
    throw new AccountError(400, "Invalid account request.");
  }
  const reader = request.body.getReader();
  const decode = new TextDecoder("utf-8", { fatal: true });
  let size = 0;
  let json = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_BODY) {
        await reader.cancel();
        throw new AccountError(413, "The account request is too large.");
      }
      json += decode.decode(value, { stream: true });
    }
    const body = JSON.parse(json + decode.decode());
    if (!body || typeof body !== "object" || Array.isArray(body)) throw new Error();
    return body;
  } catch (error) {
    if (error instanceof AccountError) throw error;
    throw new AccountError(400, "Invalid account request.");
  } finally {
    reader.releaseLock();
  }
}

function emailFrom(value) {
  const email = typeof value === "string" ? value.trim().toLowerCase() : "";
  if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    throw new AccountError(400, "Enter a valid email address.");
  }
  return email;
}

function passwordFrom(value, newPassword = false) {
  if (typeof value !== "string" || value.length < (newPassword ? 12 : 1) ||
      Buffer.byteLength(value, "utf8") > 72) {
    throw new AccountError(400, newPassword
      ? "Use a password of at least 12 characters and no more than 72 UTF-8 bytes."
      : "Enter your password.");
  }
  return value;
}

function otpFrom(value) {
  if (typeof value !== "string" || !/^\d{6,10}$/.test(value)) {
    throw new AccountError(400, "Enter the code from your email.");
  }
  return value;
}

function upstreamProblem(error) {
  if (error?.status === 429) throw new AccountError(429, "Too many attempts. Wait a few minutes and try again.");
  if (!error?.status || error.status >= 500) throw new AccountError(503, AUTH_UNAVAILABLE);
}

function confirmed(user) {
  return user?.email_confirmed_at && user.is_anonymous !== true && typeof user.email === "string" &&
    /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(user.id);
}

export function createAccountHandler({ env = process.env, fetcher = (...args) => fetch(...args) } = {}) {
  function client(config, { access, admin = false } = {}) {
    return createClient(config.url, admin ? config.secret : config.publishable, {
      auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
      global: {
        headers: access ? { Authorization: `Bearer ${access}` } : {},
        fetch: (url, options) => fetcher(url, { ...options, redirect: "error", signal: AbortSignal.timeout(8000) }),
      },
    });
  }

  async function verifiedUser(auth, access) {
    if (!access) return null;
    const { data, error } = await auth.getUser(access);
    if (error) {
      upstreamProblem(error);
      return null;
    }
    return confirmed(data.user) ? data.user : null;
  }

  async function resolveSession(request, config, headers, auth) {
    let access = readCookie(request, ACCESS);
    const refresh = readCookie(request, REFRESH);
    let user = await verifiedUser(auth, access);
    if (user) return { user, access };
    if (refresh) {
      const result = await auth.refreshSession({ refresh_token: refresh });
      if (result.error) upstreamProblem(result.error);
      const session = result.data?.session;
      access = session?.access_token;
      user = await verifiedUser(auth, access);
      if (user) {
        setSession(headers, session);
        return { user, access };
      }
    }
    if (access || refresh || request.headers.get("cookie")?.includes(ACCESS)) clearSession(headers);
    return null;
  }

  async function profileView(config, identity, displayName) {
    const store = client(config, { access: identity.access }).from("halo_profiles");
    const { data, error } = displayName === undefined
      ? await store.select("display_name").eq("user_id", identity.user.id).maybeSingle()
      : await store.upsert({ user_id: identity.user.id, display_name: displayName }).select("display_name").single();
    if (error) throw new AccountError(503, AUTH_UNAVAILABLE);
    return {
      state: "signed-in",
      account: { email: identity.user.email, display_name: data?.display_name ?? "" },
      can_delete: Boolean(config.secret),
      provider_key_sync: Boolean(config.secret && vaultConfigured(env)),
      ...(env.HALO_ENABLE_PROVIDER_KEY_COPY === "true" && config.secret && vaultConfigured(env)
        ? { provider_key_copy: true } : {}),
    };
  }

  async function dispatch(body, request, config, headers) {
    const auth = client(config).auth;
    const accountUrl = config.requestOrigin + "/account";
    switch (body.action) {
      case "sign-up":
      case "resend":
      case "request-reset": {
        const email = emailFrom(body.email);
        const options = { emailRedirectTo: accountUrl };
        let result;
        if (body.action === "sign-up") {
          result = await auth.signUp({ email, password: passwordFrom(body.password, true), options });
          // An owner misconfiguration must never create a HALO session at registration.
          if (result.data?.session) await auth.signOut({ scope: "local" });
        } else if (body.action === "resend") {
          result = await auth.resend({ type: "signup", email, options });
        } else {
          result = await auth.resetPasswordForEmail(email, { redirectTo: accountUrl });
        }
        if (result.error && (result.error.status >= 500 || !result.error.status)) upstreamProblem(result.error);
        return { message: EMAIL_SENT };
      }
      case "verify": {
        const result = await auth.verifyOtp({ email: emailFrom(body.email), token: otpFrom(body.code), type: "signup" });
        if (result.error) {
          upstreamProblem(result.error);
          throw new AccountError(400, "The code could not be verified. Request a new code if it expired.");
        }
        await auth.signOut({ scope: "local" });
        return { message: "Email verified. You can sign in now." };
      }
      case "reset": {
        const password = passwordFrom(body.password, true);
        const result = await auth.verifyOtp({ email: emailFrom(body.email), token: otpFrom(body.code), type: "recovery" });
        if (result.error || !result.data?.session) {
          if (result.error) upstreamProblem(result.error);
          throw new AccountError(400, "The reset code could not be verified. Request a new code if it expired.");
        }
        const updated = await auth.updateUser({ password });
        await auth.signOut({ scope: updated.error ? "local" : "global" });
        if (updated.error) {
          upstreamProblem(updated.error);
          throw new AccountError(400, "Could not update the password. Request another code and choose a new password.");
        }
        clearSession(headers);
        return { message: "Password changed. Sign in with your new password." };
      }
      case "sign-in": {
        const result = await auth.signInWithPassword({ email: emailFrom(body.email), password: passwordFrom(body.password) });
        if (result.error) upstreamProblem(result.error);
        const session = result.data?.session;
        const user = await verifiedUser(auth, session?.access_token);
        if (!user) throw new AccountError(401, "Could not sign in. Check your credentials and verify your email.");
        setSession(headers, session);
        return profileView(config, { user, access: session.access_token });
      }
      case "session":
      case "save-profile":
      case "delete":
      case "logout": {
        if (body.action === "logout") {
          let revoked = false;
          try {
            const identity = await resolveSession(request, config, headers, auth);
            revoked = !identity || !(await auth.admin.signOut(identity.access, "local")).error;
          } catch {
            // Clearing this browser's cookies remains possible when the provider is unreachable.
          }
          clearSession(headers);
          return { state: "guest", message: revoked ? "Signed out." :
            "Signed out in this browser. HALO could not confirm that the provider session was revoked." };
        }
        const identity = await resolveSession(request, config, headers, auth);
        if (!identity) {
          if (body.action === "session") return { state: "guest" };
          throw new AccountError(401, SIGN_IN_REQUIRED);
        }
        if (body.action === "save-profile") {
          const name = typeof body.display_name === "string" ? body.display_name.trim() : null;
          if (name === null || [...name].length > 80) throw new AccountError(400, "Use at most 80 characters for your display name.");
          return profileView(config, identity, name);
        }
        if (body.action === "session") return profileView(config, identity);
        if (!config.secret) throw new AccountError(503, "Account deletion is unavailable on this deployment.");
        if (body.confirmation !== DELETE_CONFIRMATION) throw new AccountError(400, "Type DELETE to confirm account deletion.");
        const reauth = await auth.signInWithPassword({ email: identity.user.email, password: passwordFrom(body.password) });
        if (reauth.error) upstreamProblem(reauth.error);
        const freshUser = await verifiedUser(auth, reauth.data?.session?.access_token);
        if (freshUser?.id !== identity.user.id) {
          await auth.signOut({ scope: "local" });
          throw new AccountError(401, "Could not confirm your account password.");
        }
        const { error } = await client(config, { admin: true }).auth.admin.deleteUser(identity.user.id);
        if (error) {
          await auth.signOut({ scope: "local" });
          throw new AccountError(503, "Could not delete the account. Please try again.");
        }
        clearSession(headers);
        return { state: "guest", message: "Your HALO account and profile were deleted." };
      }
      default:
        throw new AccountError(400, "Unknown account action.");
    }
  }

  return async function handle(request) {
    const headers = responseHeaders();
    const json = (data, status = 200) => Response.json(data, { status, headers });
    const config = configuration(request, env);
    if (request.method === "GET") return json({ state: config ? "available" : "unavailable" });
    if (request.method !== "POST") return json({ error: "Use GET or POST." }, 405);
    if (!config) return json({ state: "unavailable", error: AUTH_UNAVAILABLE }, 503);
    if (request.headers.get("origin") !== config.requestOrigin) {
      return json({ error: "Open the account page from the HALO website." }, 403);
    }
    try {
      return json(await dispatch(await readBody(request), request, config, headers));
    } catch (error) {
      if (error instanceof AccountError) return json({ error: error.message }, error.status);
      return json({ error: AUTH_UNAVAILABLE }, 503);
    }
  };
}

const handle = createAccountHandler();
export const GET = handle;
export const POST = handle;
