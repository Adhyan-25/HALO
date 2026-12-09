# HALO: remaining work

**Checked:** December 9, 2026 against GitHub [`main` at `c49c341`](https://github.com/Adhyan-25/HALO/tree/c49c3413a4d7dfb55db6d6639530efb3571328b5) and the original *HALO Incremental Codex Prompts v2*. This covers pushed code, not unpushed Codex work. Task IDs are preserved; the playbook put 14, 14A and 14B before 02.

## First task for any collaborator: merge the intended changes and deploy

- [ ] **Integration and production deployment (do this before picking up another backlog task).** Inventory the intended HALO changes in open PRs, branches, and any Codex work that still needs to be pushed. Confirm scope with the maintainer, review the diffs, and exclude stale or experimental changes. Bring the intended changes into `main` through reviewed PRs, resolve conflicts, and run the relevant checks. Push Codex-only work to a review branch first; don’t count it as merged until it appears on `main`.
- [ ] **Verify the production website.** Once merged, confirm Vercel deploys the resulting `main` commit to the production domain. Open the live site, smoke-test the changed pages and Workbench flows, and record the merged SHA, production URL, and checks in `docs/IMPLEMENTATION_PROGRESS.md`. A preview or a successful build alone does not close this task. Coordinate the merge with the maintainer: pushes to `main` also trigger HALO’s Windows release workflow.
- [ ] **Reconcile task status after deployment.** Find the source branch, PR, or Codex changes for **02 (reasoning-effort explorer)** and **03 (subscription comparison)**. They were not found in the audited `main` snapshot; work outside it is not independently verified. Check each against its acceptance criteria and mark it complete only after confirming the intended implementation is merged and works on production. If the source cannot be located or is partial, record exactly what is missing before rebuilding anything.

## Collaborator note: recheck completed tasks

Before relying on any checked task, recheck it against the current `main`, not just this snapshot. Open the original task’s acceptance criteria, verify each requirement in the current implementation, and rerun the relevant tests and smoke checks. Record the commit, checks run, and any gaps in `docs/IMPLEMENTATION_PROGRESS.md`. If a requirement is missing, regressed, or still unverified on a required platform, uncheck the item and note exactly what remains. A green test suite alone does not verify hosted or native Windows behavior.

## Recommended next picks after integration and deployment

1. **Task 13A · Whole-workflow routing benchmark.** Start with a small, reproducible comparison before adding more ranking rules.
2. **Task 14/14A · Verify hosted accounts and saved connections.** The maintainer handles deployment settings; a collaborator can prepare the smoke-test checklist and test fixtures.
3. **Task 05 · Preflight.** Show the estimated token/cost range and why a route is ineligible before any provider request.

## Done for the original scope

- [x] **01 · Dynamic model catalogue and free-cloud discovery.** The shared picker fetches public OpenRouter text-model metadata without a key, distinguishes verified free from paid/unknown, supports search, filters and comparison, and preserves custom IDs and cached/offline fallback metadata. Catalogue tests pass. This is not live inference or native Windows verification.

## Finish existing work

- [ ] **00 · Baseline audit and tracker.** `docs/IMPLEMENTATION_PROGRESS.md` exists, but the original feature-by-feature `docs/FEATURE_AUDIT.md` is absent. Keep this checklist current and record the test evidence for each item when closing it.
- [ ] **01A · Free Cloud / OpenRouter onboarding.** The key prompt, non-inference key check, Auto Free and Strict Zero Cost guards are implemented and covered by automated tests. Verify the current flow in the hosted browser and packaged Windows app. Show the provider-reported remaining free requests when available (coordinate with 10). OpenRouter OAuth was optional; its absence is not a blocker.
- [ ] **04 · Personal AI budget optimizer.** Why HALO has a working *illustrative* USD scenario calculator with user-entered example rates and fixed allocation heuristics. It is not the full optimizer. Extract tested cost math and add currency/cache assumptions, real free-tier capacity limits, comparisons of feasible options and explicit unknowns. Keep the illustrative chart labeled as such.
- [ ] **05 · Preflight token, context and cost estimator.** The router already estimates and reserves tokens at call time. Add a no-inference pre-run view with input/output/context limits, call and retry ranges, cost assumptions and clear admission reasons; verify web/Windows parity.
- [ ] **06 · Hardware compatibility and local-model advisor.** Desktop detects RAM, certain NVIDIA GPUs and Ollama and suggests a model from a small catalogue. Add conservative shared/unknown-memory handling, clearer RAM/VRAM/context assumptions and useful manual hardware inputs for hosted users.
- [ ] **07 · Budget-aware model and reasoning router.** Cost-based eligibility, per-call allowance checks, assessment and retry/escalation are present. Finish explicit privacy/modality/quota constraints, supported-effort selection and scoring that uses measured quality, latency and retry risk, with decision traces. Do not assume the pinned comparison policy is a universal local-only privacy control.
- [ ] **08 · Personalized statistical routing.** Recent stage failures can already influence selection. Add smoothed, minimum-sample estimates with version/effort awareness, measured cost and latency, explanations, and reset/opt-out; no extra inference for learning.
- [ ] **09 · Offline workload simulator.** The Why HALO calculator is not a simulator, and the old fake Workbench execution path was removed. If kept on the roadmap, build a separate seeded what-if tool with quotas, failures and retries. Do not bring mock model runs back into the real Workbench.
- [ ] **10 · Usage analytics and quota forecasting.** Per-run usage, estimated spend and history exist. Add historical totals and trends, retry-safe accounting, and optional OpenRouter quota via the authenticated key metadata endpoint. Label HALO-only vs. provider data and leave forecasts unknown when the inputs are missing.
- [ ] **12 · Reusable workflow engine and task types.** General tasks already support validated plans, dependencies, bounded retries and traces. The playbook’s deterministic, purpose-built workflows and their fixture/compatibility checks are not complete. Decide whether to keep structured extraction and grounded document comparison alongside the general-purpose router.
- [ ] **13 · Reproducible evaluation suite.** Workbench can compare live policies, and routing unit tests exist. Add one reproducible offline command with versioned fixtures, expected outcomes, equivalent limits, separate failure counts and JSON/CSV output. Live evaluation must remain opt-in.
- [ ] **14 · Sign-up, login and account management.** Web auth code, migrations and automated coverage exist; Windows currently hands off to the system browser. Verify hosted signup, typed verification/reset email delivery, session flow and deletion. Check current SMTP and server configuration rather than assuming notes reflect production. Native sign-in/settings sync is not verified.
- [ ] **14A · Secure provider-key vault and cross-device connections.** Hosted encrypted vault and Windows Credential Manager code exist and have automated coverage. Confirm hosted server configuration and live account isolation without exposing credentials. Windows-to-hosted vault access still needs secure device authorization if cross-device access is in scope.
- [ ] **14B · Owner admin and safe testing dashboard.** Owner-only API/UI, bootstrap, migrations and mock tests exist. Confirm production migration and owner setup with the maintainer, then check owner access and member denial. Catalogue/subscription metadata is read-only until HALO owns records to manage.
- [ ] **15 · Interface and accessibility.** Workbench, navigation and visual polish exist. Verify mobile and Windows layouts, keyboard focus, contrast, reduced motion and empty/error states. Add navigation only for implemented features.

## Not found as complete on main

- [ ] **02 · Reasoning-effort explorer.** Not found in the audited `main`; locate and verify any existing branch/Codex work first. The finished feature needs source-backed, versioned quality/usage data and comparable charts, with missing or incompatible results labeled.
- [ ] **03 · AI subscription comparison.** Not found in the audited `main`; locate and verify any existing branch/Codex work first. The finished feature needs a public, source-backed comparison that separates subscription entitlements, API credits and context windows and labels dynamic limits.
- [ ] **11 · Model release and price-change history.** Build bounded snapshots and a change log on the existing catalogue; an outage or a missing feed entry is not a confirmed delisting.
- [ ] **16 · Final security and reliability sign-off.** Existing tests are not a full release sign-off. Record a defensive review and actual web/Windows smoke evidence for the same release, along with any gaps. Leave it open until that report exists.

## New: 13A · Score the entire routing workflow

- [ ] Build a 10-brief fixture set from synthetic notes, with expected facts and supporting excerpts; include an insufficient-evidence case that should be rejected. Use the current router where possible, not a second production engine.
- [ ] Compare **local-first with a bounded cloud retry** against **cloud-only**, holding the task, evaluation rules, cloud model and budget constant. Report citation accuracy, completion/rejection, end-to-end latency, cloud tokens, retries and estimated cost. Report failures separately and compare tokens among matched successful runs.
- [ ] Start with mocked providers in CI. If a maintainer opts into live runs, show estimated calls/cost first, use approved credentials and keep privacy/zero-cost restrictions hard. Publish what the benchmark shows, including cases where local-first loses. The contest inspired the comparison; reuse no contest code or scoring formula.

## Consider: opt-in support for community local models

- [ ] **Evaluate support for explicitly selected local models, including variants their publishers describe as “uncensored.”** Check whether HALO’s existing Ollama discovery and manual model IDs already cover these models before designing a separate feature. Prefer extending the current local-model picker instead of adding a separate inference path.
- [ ] If there’s a gap, let users add a compatible model from a named, trusted source. Show its publisher, version, license, download size, and estimated memory requirements. Label publisher descriptions clearly; don’t imply that HALO has verified a model’s behavior.
- [ ] Keep these models off by default for automatic routing. Put a user-selected model in the routing pool only after explicit opt-in; keep Local Only, Strict Zero Cost, cloud fallback settings, and normal access controls intact. Don’t install a model automatically or send a local request to a cloud provider without the user’s existing routing permission.
- [ ] Check discovery, installation or importing, removal, and clear error states for incompatible models or insufficient memory. Verify that opting out removes the model from routing and that local-only runs make no cloud calls.

## Verification on the checked revision

- JavaScript: **68 passed, 0 failed**, using Node 24 in this check (the repository declares Node 22).
- Python: **49 passed, 1 skipped, 0 failed** on Linux (50 discovered).
- Read the source, tests, and [implementation notes](https://github.com/Adhyan-25/HALO/blob/c49c3413a4d7dfb55db6d6639530efb3571328b5/docs/IMPLEMENTATION_PROGRESS.md). No live inference, hosted sign-up/reset, or native Windows run was performed. No credentials, production settings, or repository files were changed by this audit.
