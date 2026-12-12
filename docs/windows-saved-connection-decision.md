# Roadmap #14: Windows access to a saved account connection

**Status:** CLI pilot implemented in source and disabled by default. Initial scope is one direct text request from the CLI. Windows Desktop pairing remains a separate future decision.

## What HALO does today

The Windows app opens the hosted Account page in the system browser ([app.py](../app.py)). The browser session stays there in host-only, HttpOnly, Secure, SameSite Strict cookies. Hosted Workbench uses a saved connection only on explicit opt-in; the relay resolves the current user's encrypted vault entry and decrypts it server-side ([api/relay.mjs](../api/relay.mjs), [api/vault.mjs](../api/vault.mjs)). Windows BYOK stays in the current OS user's Credential Manager ([credential_store.py](../credential_store.py)); it neither imports from nor writes to the hosted vault.

## CLI pilot

- Require the explicit `--saved-connection` option, one exact `--model PROVIDER:MODEL`, and matching `--allow-cloud PROVIDER:MODEL`. Limit the grant to one direct text request to that provider and model. Do not extend this pilot to Smart routing, task handoffs, images, tools, sources, or retries.
- Show the fixed `halo-adhyan-25.vercel.app/cli-pair.html` page and a 10-character code. Open that HTTPS address in the system browser when available. Require sign-in to an existing verified HALO account and a fresh approval naming the exact provider and model. Sign-in and approval make no model request.
- Use an opaque, one-use token held in memory and scoped to the pairing grant. The code expires after five minutes. The grant expires two minutes after redemption or after one use. Do not persist or refresh the token. Never pass browser cookies, session JWTs, provider keys, private codes, or pairing tokens through command arguments, renderer data, or logs.
- A successful pairing authorizes only the single approved model request. Resolve the selected saved key on the server after the request's provider/model, budget, and policy checks. Do not expose the key or add vault list, read, write, export, account profile, or administration access.
- Provider connection rotation or deletion and account deletion invalidate an unconsumed grant. Browser sign-out does not immediately revoke an already-issued single-use grant. The short expiry and one-use scope bound its lifetime. An already-dispatched provider request cannot be recalled.

## Desktop authorization proposal

- Windows starts pairing only after the user chooses **Use a saved account connection**. Open the canonical, owner-approved HTTPS origin in the system browser. Require a verified account and fresh confirmation that shows the matching short code, device label, selected provider and permission, and explains that prompts sent through this path go to the hosted relay and provider. No typing passwords into Windows, third-party browsers embedded in HALO, automatic approval, or inference on sign-in. See [RFC 8628 §§3, 5](https://www.rfc-editor.org/rfc/rfc8628.html) and [RFC 8252 §8.12](https://www.rfc-editor.org/rfc/rfc8252.html).
- Use a device authorization exchange modeled on RFC 8628, not a browser cookie/JWT handoff. Store private code and token digests server-side, expire pending requests after five minutes, rate-limit guessing and polling, obey `slow_down`, and stop on cancel, denial or timeout. Consume an approved grant atomically once. Treat the short code as an identifier for confirmation, never as a bearer credential.
- Start with a short-lived opaque device token held in the native process, not the renderer, with no refresh or indefinite pairing. Allow only **run through this one saved provider connection** for the immutable account ID and exact connection generation. Never allow vault read/list/write/export, access to another connection, profile/admin rights, or prompt/history sync. The relay checks token audience, scope, expiry, account/connection state and rate limits on every call, then resolves the key server-side after routing/budget checks. Fail closed on unavailable authority. Never copy or log a provider key, browser JWT/cookie, private device code, or device token. Revoke the grant from Account or Windows; connection rotation/removal and account deletion invalidate it. An already-dispatched provider request cannot be recalled. See [RFC 9700 §§2.2–2.3](https://www.rfc-editor.org/rfc/rfc9700.html).
- The local Credential Manager flow remains independent, including when account service is down. Revocation does not touch local credentials; a failed hosted request must not silently use a different key, provider, or cloud route.

## Before any CLI rollout

1. Apply [the pairing migration](../supabase/migrations/20261212100000_halo_cli_pair.sql) to the hosted HALO Supabase project. Keep direct access to the pairing tables and RPC blocked for browser roles.
2. Verify the existing account vault works on `https://halo-adhyan-25.vercel.app`. Set `HALO_CLI_PAIRING_ENABLED=1` in the production Vercel environment and redeploy the same approved commit.
3. Pair from a disposable verified account with a saved test connection. Confirm exact-model approval and one-use consumption, then publish the npm build. Remove the environment flag and redeploy to disable the path.

Test with mock providers and disposable accounts: correct-account approval, mismatched code, wrong origin/account/provider/model, denied/canceled/expired grants, polling backoff, parallel redemption (one success), revoked or rotated connections, locked/deleted accounts, relay and authority outages, strict-zero-cost and allowance checks, and absence of secrets in responses, IPC, storage and logs. Verify no inference happens during pairing, and the one-use grant cannot make a second request. The account vault migration and production availability, and one live verified disposable-account flow, are owner setup and live verification required before calling this shipped. Browser sign-out does not immediately revoke the single-use grant.

Persistent pairings, refresh tokens, browser sign-out revocation, Smart routing, and Desktop pairing stay outside this pilot.
