# Implementation progress

## Task 01 — Dynamic model catalogue and free-cloud discovery

### Starting point

- The Workbench already shared one `MODELS` registry across the browser and desktop. It supported primary and fallback selection, search, basic filters, model details, manually entered IDs, provider key onboarding and installed Ollama discovery.
- Python and Vercel already forwarded OpenRouter inference to a fixed provider URL. Their model ID validators rejected OpenRouter's leading-tilde aliases. The registry contained one bundled OpenRouter router entry and did not refresh public metadata.
- The working tree and staged diff were clean before the task. No repository `AGENTS.md` was found.

### Implemented

- The existing picker merges text chat entries from [OpenRouter's public models endpoint](https://openrouter.ai/docs/api/api-reference/models/list-all-models-and-their-properties) into `MODELS` under the OpenRouter provider namespace. Direct providers and manually configured IDs retain their own metadata. Selected or configured discovered IDs survive a refresh that removes their metadata.
- The shared Workbench fetches on picker open and supports manual refresh. The request omits credentials, sends no prompts and uses a six-second timeout. One snapshot in the existing browser storage is fresh for six hours. A failed refresh preserves the last good snapshot and marks it stale. The bundled registry is the first-use offline fallback.
- Model details and comparison show source, refresh time, listing date, availability, token limits, modalities, supported parameters and price units. Search, sort and filters use the same picker for both slots. Compare accepts up to three entries.
- HALO reports zero text token rates separately from verified free text. The latter requires fresh metadata with explicit zero input, output, request and basic cache charges, no nonzero or unrecognized published charges, and no conditional pricing overrides. The [OpenRouter model schema](https://github.com/OpenRouterTeam/docs/blob/main/guides/overview/models.mdx) distinguishes token, request and conditional prices. Actual endpoint and account terms can vary.
- OpenRouter aliases with a leading tilde pass the scoped model ID check in both adapters. Browsing needs no setup. Real use still follows the existing provider key form and retains existing routing and billing estimate behavior.

### Verification

- `node --test tests/*.test.cjs` passed all 42 tests.
- `python -m unittest discover -s tests -p 'test_*.py'` passed all 40 tests. The local model download test intentionally logged its mocked disk-full failure.
- `node --check` passed for `web/model-catalogue.js`, `web/app.js`, `web/task-routing-ui.js` and `api/relay.mjs`. `python -m py_compile app.py providers.py` and `git diff --check` passed.
- A local Edge smoke check using Playwright passed with mocked catalogue data. It covered anonymous browsing, verified-free and zero-rate filters, context sorting, comparison, existing key onboarding, custom selection across reloads, stale cache after a failed refresh and simulator selection. It observed zero inference requests. The page also logged pre-existing console messages for the blocked inline loading script and missing local wordmark.
- A second Edge smoke check cleared the isolated browser profile's saved catalogue, blocked the catalogue request, then ran a General task through the bundled simulator without source notes. It passed without an inference request.
- `python tools/build_desktop.py` passed in an isolated Windows source copy with the existing desktop virtual environment. It produced a 12.7 MiB `HALO.exe`. The archive contained the catalogue script and Workbench, and the SHA-256 matched the generated manifest. The Edge checks exercised the shared Workbench served from source.

### Boundaries

Only public OpenRouter text chat metadata is discovered. Account limits, uptime, billing terms, direct-provider prices, subscriptions and multimodal execution are outside this task. Catalogue prices do not alter the routing budget. OpenRouter key linking changes are deferred to Task 01A. No billing changes, live inference, deployment, release, migration, commit or push was performed.

## Task 01A — Free Cloud suggestion and OpenRouter onboarding

### Verified starting point

- The working tree already contained uncommitted Task 01 catalogue changes, including the shared picker, anonymous metadata refresh, a verified-free filter, model limits, and a bundled `openrouter/free` entry. The existing modal opened for locked providers. Both relays already supported OpenRouter text inference.
- The generic key form offered plaintext browser persistence and a live completion for connection checks. Neither relay validated a key with OpenRouter metadata or enforced a strict zero-cost policy. Both workflows already tracked per-run cloud attempts and token use. There was no repository `AGENTS.md`.

### Changes

- Free Cloud reuses the provider dialog. Unconnected users can dismiss it with Escape, connect with a masked key, then select Auto Free or a compatible catalogue variant. Existing connections skip the prompt. OpenRouter keys are session-only, and the form distinguishes validated, saved and validation unavailable. The old local-storage key moves to the active session when read.
- Both relays validate against [GET /api/v1/key](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key), without a completion. They return a status only. A rejected key does not replace the current key. A temporary metadata outage can save an unverified key for the current session. No remaining account-wide free quota is inferred from spend or key metadata.
- Free Cloud selection enables Strict Zero Cost in Settings. The workflows screen out paid candidates, and both relays independently enforce the policy for each request. Auto Free relies on [OpenRouter's free router contract](https://openrouter.ai/openrouter/free). Specific models require canonical `:free` IDs and complete zero pricing in fresh public metadata, including request and cache rates. The relay sends one model with a [zero provider price ceiling](https://openrouter.ai/docs/guides/routing/provider-selection), disables web search and file processing, and rejects caller-supplied add-ons or fallback models. The legacy Python brief routes reject strict live requests and direct users to the Workbench.
- The dialog shows policy checked December 8, 2026, based on [OpenRouter pricing](https://openrouter.ai/pricing), [limits](https://openrouter.ai/docs/api-reference/limits) and the [free-model collection](https://openrouter.ai/collections/free-models). HALO's usage panel distinguishes observed attempts and tokens from provider request quota and account credits.

### Verification

- `node --test tests/*.test.cjs` passed 46 tests. `python -m unittest discover -s tests -p 'test_*.py'` passed 44 tests. The existing Python suite emitted its expected mocked disk-full log.
- `node --check` passed for `web/app.js`, `web/general-workflow.js`, `web/model-catalogue.js` and `api/relay.mjs`. `python -m py_compile app.py providers.py` and `git diff --check` passed.
- Headless Edge smoke checks against the shared Workbench served locally passed with mocked local and hosted runtime metadata. They covered opening Free Cloud, Escape, official link targets, specific model context and output limits, metadata validation, session storage, connected bypass, replacement during validation outage, and disconnect. The passing flows made no inference requests. The native WebView was not exercised separately.
- `python tools/build_desktop.py` passed in a disposable Windows source copy using the existing desktop virtual environment. The 12.8 MiB package matched its SHA-256 manifest, and its bundled Workbench and JavaScript matched the onboarding source assets.

### Scope and limitations

A real account is only needed to use OpenRouter. OAuth/PKCE and HALO sign-in and syncing were left out. Account/desktop credential persistence is deferred to Tasks 14 and 14A. Other providers retain their existing connection behavior outside Strict Zero Cost. Specific free models with incomplete pricing are excluded, so Auto Free can be the only option. No live inference, billing, deployment, release, remote migration, commit or push was performed.

## Task 14 — HALO accounts

### Starting point and scope

- The current tree already supported anonymous Workbench use, local desktop history and provider key connections. It had no HALO auth or account sessions, user schema, or Supabase configuration. The connected Supabase project inventory was empty and Vercel reported no project integrations in its listing. No repository `AGENTS.md` was found. Task 01 and Task 01A changes were present in the working tree.
- The new account page supports registration, typed email verification, password sign-in and reset, a display name, logout, and password-confirmed deletion. Vercel runs the pinned Supabase SDK in its account function. Supabase Auth remains the authority for verified emails, passwords, sessions and rate limits. Cookies are HttpOnly, Secure, SameSite Strict and host-only. Account requests require an exact allowed origin, and profile access uses the verified Supabase identity and row-level security.
- Desktop opens the account page in the system browser when the owner sets `HALO_ACCOUNT_ORIGIN`. Without configuration it displays **Accounts unavailable** and offers the guest Workbench. The Vercel page also supports this guest state. Account sessions, passwords, and server keys stay out of the desktop runtime.
- Added one versioned profile migration, local code templates, a safe environment example and owner setup for the Free plan. Prompt/history sync is off. The account API reports provider key sync as disabled for Task 14A. Task 14B admin bootstrap is outside this work.

### Verification

- `npm ci` installs the pinned server SDK and test-only Postgres dependency. `node --test tests/*.test.cjs` passed 56 tests, covering the SDK with mocked upstream calls and actual profile isolation and deletion cascade in disposable Postgres.
- `python -m unittest discover -s tests -p 'test_*.py'` passed 47 tests, including guest account entry, origin checks and the desktop browser handoff. The existing disk failure test logged its expected mocked error.
- `node --check api/account.mjs`, `node --check web/account.js`, `python -m py_compile app.py`, Vercel JSON parsing and `git diff --check` passed. A narrow-viewport Edge smoke check against the local account handler with mocked Supabase passed registration, email verification, secure cookie handling, profile save/reload, logout and the unavailable guest state.
- `python tools/build_desktop.py` passed in a disposable Windows source copy using the existing desktop virtual environment. It produced a 12.8 MiB verification build.

### Pending owner setup

See [ACCOUNT_SETUP.md](ACCOUNT_SETUP.md) for the service comparison, checklist and exact environment settings. Live Supabase, real email delivery and hosted preview tests are pending. No configured HALO Auth project was available and the local Docker daemon was inactive. The current Free plan restricts the default SMTP service, so hosted use of the supplied code templates requires approved custom SMTP. No project was provisioned, no remote migration was applied, and nothing was deployed, released, committed or pushed for this task.
