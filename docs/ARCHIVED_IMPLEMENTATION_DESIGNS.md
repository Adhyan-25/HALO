# Archived implementation plans and designs

These original planning documents are kept together for historical context. For current status, use [the implementation handoff](IMPLEMENTATION_PROGRESS.md) and [feature roadmap](HALO_FEATURE_ROADMAP.md). Content is preserved with heading levels adjusted; references between archived plans identify the related specs below.

## docs/superpowers/plans/2026-12-08-auto-desktop-releases.md

## Automatic Desktop Releases Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Publish a versioned Windows EXE after each successful `main` update so installed HALO Desktop builds can find it through the existing updater.

**Architecture:** Extend the current GitHub Actions desktop workflow to calculate a monotonically increasing patch version and publish a stable GitHub release on pushes to `main`. Inject that build version into the packaged runtime without changing the checked-in fallback version used for local builds.

**Tech Stack:** GitHub Actions, PowerShell, GitHub CLI, Python, PyInstaller.

**Spec:** See the archived desktop release specification below.

### Global Constraints

- Existing desktop updater uses stable `desktop-vX.Y.Z` releases and a `HALO.exe` asset.
- No automatic app restart or update installation.
- Only committed changes on `main` ship in automatic builds.
- Keep `workflow_dispatch` artifact-only behavior.

### Review Focus

- First release or missing stable release falls back to `app_version.py` before incrementing the patch.
- `0.3.9` increments numerically to `0.3.10`.
- Manual dispatch does not publish a stable release.
- Packaged executable reports the generated version, not the static local fallback.
- Failed CI checks never publish the release.

### File Map

- `.github/workflows/desktop.yml`: trigger on `main`, compute release version, and publish after successful packaging.
- `tools/build_desktop.py`: inject an optional workflow version into the packaged `app_version.VERSION` at startup.
- The archived desktop release specification below records the selected release policy and constraints.

### Tasks

#### 1. Embed generated build version

- [ ] In `tools/build_desktop.py`, read `HALO_DESKTOP_VERSION` when present; otherwise preserve the existing `app_version.py` version.
- [ ] Write a PyInstaller runtime hook in `build/desktop` that assigns the selected version to `app_version.VERSION` before `desktop.py` imports it.
- [ ] Pass that hook to PyInstaller and use the selected version for Windows version metadata.

#### 2. Publish on `main` updates

- [ ] Add `push.branches: [main]` while retaining `workflow_dispatch` and existing tag builds.
- [ ] On `main` pushes, find the highest stable desktop version from GitHub releases, increment its patch (or use the checked-in version as the base), and export it as `HALO_DESKTOP_VERSION`.
- [ ] After existing checks and packaging pass, create a stable `desktop-v<version>` release targeted at the triggering commit and attach the EXE, checksum, and notices with generated release notes.
- [ ] Keep manual dispatch as artifact-only; keep tag builds validating that the tag matches the checked-in version.
- [ ] Confirm release creation is serialized so rapid pushes do not calculate the same next version.

### Verification

- Let the existing workflow's unit and frontend checks gate a real `main` release.
- Inspect the published release version, asset digest, and installed version shown by the desktop updater.
- Do not run a local build unless available on Windows x64; the GitHub Windows runner is the release builder.


## docs/superpowers/plans/2026-12-08-desktop-onboarding.md

## Desktop onboarding and compact Workbench

Goal: make the Windows download easy to find and set up, while showing routing and cloud usage only when needed.

Use the existing vanilla HTML/CSS/JS and bundled Python desktop app. Preserve the paper/rust design. The user has delegated routine design and implementation choices; no additional approval step is needed.

- [x] Add a prominent Windows download section explaining implemented desktop functions, requirements, and the complete setup guide. Add GitHub star links on the home page and Workbench (shared by desktop).
- [x] Create `/guide` with graphical and command-line paths for running Demo, connecting cloud keys, installing WebView2/Ollama, troubleshooting, and updates. Ship the guide and styles inside the executable and expose a persistent offline copy if startup fails.
- [x] Add a cloud-only usage disclosure using the effective models for the chosen routing policy. Label it as task-budget usage; handle unknown usage and over-budget results truthfully. Keep token-budget controls available for configuration.
- [x] Verify disclosures, task validation, browser Demo execution, cloud model and policy switching, guide navigation, narrow layouts, and the packaged native window. Verify packaged Demo execution and bundled help through its local API. Build desktop-v0.1.1 and update README.

Delivery target: publish desktop-v0.1.1 with checksum and notices, push source, and confirm production deployment. GitHub Releases records the published artifact and commit.

Risks to check: hidden required textarea must expand before focus; local Ollama must not trigger cloud UI by itself; old runs and model changes must not present stale percentages; unknown provider usage must never become 0%; offline help must not depend on localhost or script execution.


## docs/superpowers/plans/2026-12-08-desktop-updates.md

## HALO Desktop Updates Implementation Plan

**Goal:** Publish HALO 0.3.0 with automatic startup checks, explicit manual checks, clear up-to-date status, and a user-triggered update and restart.

**Approved design:** Check the latest stable public GitHub release in the background. Show installed/latest versions in Settings, with an Updates entry in the header. Download only on Update & restart. Verify the executable against GitHub's SHA-256 asset digest. A separate instance of the downloaded executable waits for HALO to exit, replaces it, and reopens it. Preserve all existing profile/history paths. Offline and failed downloads leave the app usable.

**Architecture:** `desktop_updates.py` owns release parsing, downloads, status, and executable replacement. The desktop launcher attaches an update manager to the loopback server. Same-origin POST routes initiate checks or updates. `web/desktop-updates.js` presents state and polls while a check/download is active. Versioned GitHub releases are the update source; website-only deployments do not replace desktop builds.

**Tech stack:** Python standard library, existing pywebview/PyInstaller, vanilla JS/CSS, GitHub Actions and releases.

- [x] Add meaningful regression tests for version selection, bad assets, corrupted/interrupted downloads, replacement retries/rollback, and HTTP origin protection.
- [x] Implement update manager and the helper entry point; maintain the existing single-instance and profile behavior.
- [x] Add Updates UI and tests for up-to-date, available, checking, downloading, and offline states; guard active tasks.
- [x] Add version metadata; automate tagged release publication with EXE, checksum, and notices; update public documentation and links.
- [ ] Run Python/JS tests, syntax checks, executable build, and packaged startup/manual check. Exercise helper replacement on temporary copies.
- [ ] Commit/review/push the release source, publish desktop-v0.3.0, verify anonymous assets, replace Desktop HALO.exe, remove Desktop Relay.exe and obsolete HALO executables, and verify the installed app reports Up to date.

**Review focus:** Network timeouts must not block startup; no downgrade; only trusted release URLs; concurrent check/update clicks; Windows one-file parent keeps an executable locked briefly; checksum failures must not close HALO; replacing a read-only target must leave the old app available.


## docs/superpowers/plans/2026-12-08-general-tasks.md

## General tasks implementation plan

Spec: The approved adaptive general tasks design is archived below.

1. Implement a shared, dependency-injected JavaScript task engine: eligible model pool, cost ordering, bounded planning, dependency handoffs, schema checks, model assessment, selective retries, complete usage accounting, and simulation clearly distinct from live results.
2. Integrate the general task router into the existing desktop/web form. Add editable routing pool settings, local discovery and custom API models, progress and step metrics. Keep the Workbench as a single task-routing flow.
3. Retire the legacy Python direct endpoints; local desktop and hosted general tasks use the same JavaScript engine and provider bridge. Add all installed Ollama models to discovery and serve the new assets.
4. Run targeted engine and server regression checks, review the complete patch independently, fix material findings, and copy only this task's files back to the original checkout after checking for concurrent edits.

No deployment, rebuild of the executable, or credentialed inference is implied. Provider prices and account free tiers are operator settings rather than assumed facts.


## docs/superpowers/plans/2026-12-08-halo-composer.md

## HALO Composer Implementation Plan

**Goal:** Present HALO as one task-routing workspace with a compact composer, model picker, and send control.

**Architecture:** Reuse the shared Workbench task input, model dialog trigger, and submit button. Keep routing-pool configuration and model connection management in Settings.

**Tech Stack:** HTML, CSS, vanilla JavaScript.

**Review focus:** Keep the toolbar responsive. Preserve keyboard access and visible focus indicators. Make it clear the user can submit a task without extra setup input.


## docs/superpowers/plans/2026-12-10-pi-provider-bridge.md

## HALO Pi Provider Bridge Implementation Plan

> **For agentic workers:** Implement and test each provider independently before connecting either to Workbench.

**Goal:** Drive one approved project task through Pi with local Ollama and consented Gemini.
**Architecture:** HALO selects one model and supplies explicit excerpt scope. Pi handles native tool calls and results; HALO retains review and application of any patch. No provider may route or authorize a tool itself.
**Tech stack:** Existing Pi Agent Core 1.9.0, native Ollama chat, Gemini tool calls and Node.js.
**Spec:** `tools/pi-harness/README.md`; no live credentials required for contract tests.

- [ ] Exercise the actual Pi agent with the two provider wire protocols, using synthetic approved excerpts and exact-patch proposals.
- [ ] Require a locally installed Ollama model with verified tools and digest; reject cloud aliases, remote hints, redirects, unsupported tool use and changed identities.
- [ ] Gate Gemini before dispatch with explicit selected provider/model and permission to send approved content. No fallback or real credentials in CI.
- [ ] Test unsupported model, malformed response, denial, timeout and budget behavior. Never count a text-only reply as evidence of tool support.
- [ ] Later: run a one-task smoke test on an idle device using a verified local model and on explicitly authorized Gemini with synthetic source only.
- [ ] Later: connect the bridge to a project-scoped Workbench flow and package it for Windows. Leave ordinary chat unchanged.


## docs/superpowers/specs/2026-12-08-adaptive-general-tasks-design.md

## HALO intelligent model routing

### Product direction

HALO is a cost-aware intelligent model router. It brings local and connected cloud models into one workbench, plans complex tasks into smaller steps, and allocates each step to an eligible model based on configured price, limits, and observed outcomes. It can assess results, retry, escalate, compare routes, and show usage through one task input.

### User flow

- The user enters one task in the Workbench.
- Settings control the enabled model pool, provider connections, routing policy, task breakdown, token allowance, and optional estimated spend limit.
- Adaptive routing begins with the lowest estimated-cost eligible model, subject to model limits and prior outcomes. A step can retry or escalate when its assessment reports unresolved issues.
- The trace explains the model choice, prompt, usage, assessment, retries, and handoffs. Users can compare adaptive, selected-model-only, and fallback-model-only policies.

### Architecture

Use the existing shared browser task engine for hosted and desktop Workbench behavior. Keep local discovery in the Python service and use the existing relay for user-connected providers. No paid LLM, GPU, or hosted weights are required for routing decisions. Model inference uses only a user's connected provider or local model. HALO is a router and has no built-in inference simulator.

### Guardrails

- Model-planning effort is an estimate, not measured compute.
- Model self-assessment is labeled as an assessment; it is not a factuality guarantee.
- Token and price admission use the available metadata and may differ from provider billing.
- Never silently make a billable generation call to inspect or validate a model connection.
- Do not send requests to disabled models or imply a response exists when no connected model is available.


## docs/superpowers/specs/2026-12-08-auto-desktop-releases.md

## Automatic Desktop Releases

### Intent

Make desktop users receive the same committed product changes that ship from the website without requiring a separate manual EXE build or release request.

### Goals

- Every successful push to `main` runs the existing Windows packaging workflow after its current checks pass.
- A successful package is published as a new stable `desktop-vMAJOR.MINOR.PATCH` GitHub release so the existing desktop updater can discover it.
- The release version increases monotonically from the newest stable desktop release and is embedded in the executable.
- The updater continues to let the user choose when to download and restart; a release must never close an active app without consent.
- Manual workflow dispatch remains useful for producing a downloadable artifact without publishing a release.

### Non-goals

- Streaming the live Vercel UI into the EXE. The desktop app keeps its bundled frontend and local Python backend.
- Installing an update or restarting the app automatically.
- Shipping uncommitted workspace changes. Only commits on `main` enter an automated release.

### Approaches

1. **Publish an EXE for each `main` push (selected).** Reuse the Windows release workflow, derive a unique patch version, embed it during packaging, and publish the executable as a stable GitHub release. This preserves the standalone app and existing updater flow; Windows build/check time is the cost.
2. **Load the hosted Vercel UI inside the EXE.** This makes frontend changes visible immediately, but couples remote UI deployments to the locally hosted API, requires cross-origin protections, and can create frontend/backend version mismatches.
3. **Keep manual desktop releases.** This is the current behavior and requires a separate release action each time, so it does not meet the request.

### Product behavior

After a successful website code push to `main`, GitHub Actions publishes the matching desktop build with a new version. The installed app checks on startup and reports the available version. Users install it from the existing Updates screen when ready.

### Constraints

- Existing local API and bundled web UI remain packaged together.
- Releases use the updater's existing stable `desktop-vX.Y.Z` tag convention and verified `HALO.exe` asset.
- Existing CI checks must pass before the release is published.
- Current uncommitted workspace changes remain outside the automated release until committed and pushed to `main`.


## docs/superpowers/specs/2026-12-08-halo-composer-design.md

## HALO task composer design

### Goals

Keep a single task input and submit behavior. Place the model picker and send action in the composer toolbar, and keep keyboard focus visible without an intrusive outline.

### Layout

The composer contains one expandable task field and a bottom control rail. The model control opens the existing model catalogue; the send button stays at the end of the rail. Settings retain routing-pool management and cost controls.

### Accessibility

The task field keeps a visible caret and selection when typing. Focus styling is scoped to the composer control. Toolbar controls have labels, keyboard operation, and visible focus states.
