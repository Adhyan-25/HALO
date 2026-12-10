# Roadmap #14: Windows access to a saved account connection

**Status:** Explore. Proposed design only; no device authorization or credentials sync is implemented.

## What HALO does today

The Windows app opens the hosted Account page in the system browser ([app.py](../app.py)). The browser session stays there in host-only, HttpOnly, Secure, SameSite Strict cookies. Hosted Workbench uses a saved connection only on explicit opt-in; the relay resolves the current user's encrypted vault entry and decrypts it server-side ([api/relay.mjs](../api/relay.mjs), [api/vault.mjs](../api/vault.mjs)). Windows BYOK stays in the current OS user's Credential Manager ([credential_store.py](../credential_store.py)); it neither imports from nor writes to the hosted vault.

## Proposed authorization

- Windows starts pairing only after the user chooses **Use a saved account connection**. Open the canonical, owner-approved HTTPS origin in the system browser. Require a verified account and fresh confirmation that shows the matching short code, device label, selected provider and permission, and explains that prompts sent through this path go to the hosted relay and provider. No typing passwords into Windows, third-party browsers embedded in HALO, automatic approval, or inference on sign-in. See [RFC 8628 §§3, 5](https://www.rfc-editor.org/rfc/rfc8628.html) and [RFC 8252 §8.12](https://www.rfc-editor.org/rfc/rfc8252.html).
- Use a device authorization exchange modeled on RFC 8628, not a browser cookie/JWT handoff. Store private code and token digests server-side, expire pending requests after five minutes, rate-limit guessing and polling, obey `slow_down`, and stop on cancel, denial or timeout. Consume an approved grant atomically once. Treat the short code as an identifier for confirmation, never as a bearer credential.
- Start with a short-lived opaque device token held in the native process, not the renderer, with no refresh or indefinite pairing. Allow only **run through this one saved provider connection** for the immutable account ID and exact connection generation. Never allow vault read/list/write/export, access to another connection, profile/admin rights, or prompt/history sync. The relay checks token audience, scope, expiry, account/connection state and rate limits on every call, then resolves the key server-side after routing/budget checks. Fail closed on unavailable authority. Never copy or log a provider key, browser JWT/cookie, private device code, or device token. Revoke the grant from Account or Windows; connection rotation/removal and account deletion invalidate it. An already-dispatched provider request cannot be recalled. See [RFC 9700 §§2.2–2.3](https://www.rfc-editor.org/rfc/rfc9700.html).
- The local Credential Manager flow remains independent, including when account service is down. Revocation does not touch local credentials; a failed hosted request must not silently use a different key, provider, or cloud route.

## Identity-only foundation (fixtures, not enabled)

The browser-to-app handoff does not sign in the current EXE. [DesktopIdentity](../desktop_identity.py) is a native state machine tested with a simulated authority. It requires a matching user code through an explicitly verified browser approval, handles denial/expiry/cancellation and polling backoff, and exposes only pending/connected/signed-out state to a future renderer. It keeps an opaque, short-lived, identity-only token in memory, never a browser password/cookie, account JWT, provider key, or refresh token. It is not instantiated by the app and cannot read vault connections, call models, or confer Admin access.

To make real desktop sign-in available, implement and review the hosted authorization authority, durable atomic one-time grant consumption, same-account approval, rate limits, revocation, fixed HTTPS origin, and native/UI integration. Set the pilot token lifetime and browser sign-out policy before enabling. The fixture is not a hosted security control. Saved provider connections need a separate reviewed relay scope; enabling identity must not enable inference.

## Before any rollout

Test with mock providers and disposable accounts: correct-account approval, mismatched code, wrong origin/account/provider, denied/canceled/expired grants, polling backoff, parallel redemption (one success), revoked or rotated connections, locked/deleted accounts, relay and authority outages, strict-zero-cost and allowance checks, and absence of secrets in client responses, IPC, storage and logs. Verify on Windows that guest/local BYOK keeps working and that approving a device makes zero provider calls.

**Owner decision:** Approve or defer a short-lived, single-provider pairing pilot and name the one hosted HTTPS origin for it. Decide the actual session lifetime and whether browser sign-out should revoke pairings before implementation. Keep persistent pairings and refresh tokens out of the pilot.
