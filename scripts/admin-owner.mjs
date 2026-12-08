import { createInterface } from "node:readline/promises";
import { pathToFileURL } from "node:url";

function configuration(env) {
  const url = (env.SUPABASE_URL || "").replace(/\/$/, "");
  const key = env.SUPABASE_SECRET_KEY || "";
  if (!/^https:\/\//.test(url) || !(key.startsWith("sb_secret_") || key.split(".").length === 3)) {
    throw new Error("Set the Supabase URL and server-only secret key in your private shell environment.");
  }
  return { url, key };
}

async function adminRequest(fetcher, config, path, options = {}) {
  const response = await fetcher(`${config.url}${path}`, {
    ...options, redirect: "error", signal: AbortSignal.timeout(8000),
    headers: { apikey: config.key, Authorization: `Bearer ${config.key}`, ...(options.headers || {}) },
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok) throw new Error("Supabase rejected the owner operation; inspect the project configuration and existing owner state.");
  return payload;
}

async function findVerifiedUser(email, { config, fetcher }) {
  const wanted = email.trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(wanted)) throw new Error("Enter a valid owner email address.");
  for (let page = 1; page <= 100; page += 1) {
    const result = await adminRequest(fetcher, config, `/auth/v1/admin/users?page=${page}&per_page=1000`);
    if (!Array.isArray(result?.users)) throw new Error("Supabase returned an invalid user page.");
    const user = result.users.find(row => typeof row?.email === "string" && row.email.toLowerCase() === wanted);
    if (user) {
      if (!user.email_confirmed_at || typeof user.id !== "string" || !/^[0-9a-f-]{36}$/i.test(user.id)) {
        throw new Error("The selected account must already exist and have a verified email.");
      }
      return user.id;
    }
    if (result.users.length < 1000) break;
  }
  throw new Error("No matching verified HALO account was found. Create and verify it through the normal account page first.");
}

export async function bootstrapOwner(email, { env = process.env, fetcher = (...args) => fetch(...args) } = {}) {
  const config = configuration(env);
  const target = await findVerifiedUser(email, { config, fetcher });
  await adminRequest(fetcher, config, "/rest/v1/rpc/halo_bootstrap_first_owner", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ target }),
  });
  return { action: "owner_bootstrapped" };
}

export async function revokeOwner(email, { env = process.env, fetcher = (...args) => fetch(...args) } = {}) {
  const config = configuration(env);
  const target = await findVerifiedUser(email, { config, fetcher });
  await adminRequest(fetcher, config, "/rest/v1/rpc/halo_revoke_owner", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ target }),
  });
  return { action: "owner_revoked" };
}

async function main() {
  if (!process.stdin.isTTY || !process.stdout.isTTY) throw new Error("Run this script interactively in a private terminal.");
  const prompt = createInterface({ input: process.stdin, output: process.stdout });
  try {
    const action = process.argv.includes("--revoke-owner") ? "revoke" : "bootstrap";
    const email = await prompt.question("Existing verified HALO account email: ");
    const phrase = action === "revoke" ? "REVOKE OWNER" : "GRANT FIRST OWNER";
    const confirmation = await prompt.question(`Type ${phrase} to continue: `);
    if (confirmation !== phrase) throw new Error("Confirmation did not match; no role was changed.");
    const result = action === "revoke" ? await revokeOwner(email) : await bootstrapOwner(email);
    process.stdout.write(`${result.action === "owner_bootstrapped" ? "First owner role granted." : "Owner role revoked."}\n`);
  } finally { prompt.close(); }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch(error => {
    process.stderr.write(`${error.message}\n`);
    process.exitCode = 1;
  });
}
