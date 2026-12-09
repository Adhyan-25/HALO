# HALO feature roadmap

This is the list of things left to build or improve. Features already present on [`main` at `45bc42a`](https://github.com/Adhyan-25/HALO/tree/45bc42a87ea14fbd5e4812898b10aab4a887ad3f) are not listed as new work. Where a feature is partly built, the item below describes only the remaining gap. See the [README](../README.md) for current capabilities and the [implementation notes](IMPLEMENTATION_PROGRESS.md) for previous checks.

## Start here: integrate and verify

1. Inventory the intended PRs, branches, and unpushed Codex work. In particular, locate existing work on the reasoning-effort explorer and API/subscription comparison before rebuilding either.
2. Review and merge the intended changes into `main`, then verify that Vercel deployed that exact commit to production. Smoke-test the changed web and Windows flows and record the commit, checks and gaps. Coordinate with the maintainer because pushes to `main` also trigger the Windows release workflow.
3. Recheck features previously marked complete against their original acceptance criteria on the current release. If a required behavior or platform has not been verified, record that gap. A green test suite is not a production check.

## Next features

| # | Feature | What to add |
| --- | --- | --- |
| 01 | **Pre-run cost and context check** | Before a request is sent, show estimated cost and token ranges, context fit, possible retries, and why a route is blocked. Keep it estimate-only and check web/Windows parity. |
| 02 | **Repeatable workflow benchmark** | Add one offline command with ten versioned synthetic briefs and expected citations. Compare local-first with bounded fallback against cloud-only using the same limits. Report completion, citation accuracy, latency, cloud calls, retries and estimated cost; distinguish failures and mock results from live evidence. |
| 03 | **Reasoning-effort explorer** | Show which models support effort settings and compare quality, latency and usage at each setting using versioned evidence. Label missing or incompatible results instead of ranking them. |
| 04 | **AI plan and API cost comparison** | Build a source-linked comparison that keeps consumer subscriptions, API pricing and credits, free tiers, and context/usage limits separate. Date-stamp changing limits. |

## Later features

| # | Feature | What to add |
| --- | --- | --- |
| 05 | **Model price and release history** | Keep bounded snapshots and show changes in availability and pricing. Distinguish a feed outage from a confirmed delisting. |
| 06 | **Personal AI budget planner** | Turn the illustrative calculator into a planner with tested cost math, currency and cache assumptions, and feasible options within known limits. Mark unknown inputs clearly. |
| 07 | **More reliable local-model recommendations** | Explain RAM, VRAM, and context assumptions; handle shared and unknown memory; allow manual hardware input when the browser cannot detect the machine. Basic detection and Ollama suggestions already exist. |
| 08 | **Routing preferences and constraints** | Text runs honor privacy and allowance controls and show actual routing decisions, including candidates blocked by limits and genuine fallback. Low, Medium, and High are forwarded for Groq GPT-OSS 20B/120B only; support for other adapters and non-text routing remain open. |
| 09 | **Opt-in routing that learns from past runs** | Base suggestions on enough comparable samples, distinguish model versions and effort settings, and add explanations, reset and opt-out without running extra inference. |
| 10 | **Usage dashboard and quota visibility** | History has retry-safe 7- and 30-day filters and a daily CSV. An explicit OpenRouter key check can report the provider’s current key limit and free-model request allowance when available. This is separate from provider-wide credits and billing; real credentials have not been tested. |
| 11 | **Reusable task templates** | Add validated templates and fixtures for structured extraction and source-grounded document comparison, if kept. Reuse the general workflow engine instead of creating another router. |

## Explore before building

| # | Feature | What to consider |
| --- | --- | --- |
| 12 | **Community local-model onboarding** | HALO already discovers installed Ollama models, so do not build a second local runtime. Consider an opt-in picker or install flow for compatible community models, including variants publishers call “uncensored.” Show source, license, version, size and estimated memory. Keep them out of automatic routing until explicitly enabled and preserve local-only and fallback settings. |
| 13 | **Offline what-if simulator** | If users need planning before choosing a model, build a separate reproducible simulator for quotas, failures and retries. Never put fake execution back into the real Workbench. |
| 14 | **Access a saved account connection from Windows** | Only if cross-device use is needed: design an explicit device authorization flow. Keep the existing Windows credential store separate; never expose provider keys to the UI. |

## Release checks, not new features

- [ ] Verify hosted sign-up, verification and password-recovery email, deletion, and saved connections using current server settings. These flows have code in the repo; do not recreate them as roadmap features.
- [ ] Verify the owner/admin role setup and permissions in the deployed environment.
- [ ] Smoke-test Free Cloud and Strict Zero Cost, keyboard/mobile layout and Windows behavior. Record release-level security and reliability checks on the same commit.
- [ ] Record unfinished checks in the [implementation notes](IMPLEMENTATION_PROGRESS.md); do not move historical test counts into this roadmap.
