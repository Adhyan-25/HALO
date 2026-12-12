# HALO feature roadmap

Use the [current handoff](IMPLEMENTATION_PROGRESS.md#current-handoff) to see what is shipped, tested only, or blocked. This roadmap describes remaining work, not a release assertion. The [README](../README.md) is the user-facing guide.

## Start here

1. Verify the current Windows artifact and live web application separately, including guest chat, the local document editor and the reported OpenRouter rate-limit behavior. Record exact SHAs and what was only fixture-tested.
2. Claim one remaining task, branch from current upstream `main`, and test it through the actual entrypoint before opening a PR.
3. Keep coding help, writing, study and everyday questions as the primary experience. Advanced tools should support that experience, not replace it. Expand Pi or project permissions only with an explicit, reviewed scope.

## Smart routing milestones

The primary workflow starts with a plain task. Smart chooses among eligible models. Direct pins the chosen model. Project excerpts are an optional source workflow, with approval and citations scoped to that workflow.

1. **Delivered.** Prompt-only CLI commands use the shared Workbench router. Direct mode pins one model. During an interactive Smart run, /model changes upcoming stages and preserves the current run's results and budget.
2. **Next.** Build on the shared router's existing planning and text handoffs. Select models for individual assignments using each step's capabilities and limits. Retain completed steps so the next model gets the context it needs.
3. **After that.** Continue unfinished steps across context limits, output cutoffs, or provider quotas when another eligible model fits. Honor the run's permissions and budget. Verify with a prompt-only offline task that assigns work to multiple models, simulates a limit, and resumes with the remaining work. Connect bounded Pi tool steps to the same runner after that behavior is proven.

## Next features

| # | Feature | What to add |
| --- | --- | --- |
| 01 | **Pre-run cost and context check** | The Workbench already has an estimate-only preflight for text routes. [Provider estimate sources and unknowns are documented](WORKBENCH_ESTIMATES.md). Verify the Estimate interaction on a real Windows/WebView2 install. |
| 02 | **Repeatable workflow benchmark** | The [offline replay](../tools/workflow_benchmark.py) already compares local-first and cloud-only on ten synthetic briefs. The Harness page shows the versioned replay, including paired citation outcomes for those source-grounded fixtures, stop reasons, and an offline CSV download. Live quality, latency, and billing evidence remain unmeasured; keep that future work separate from the synthetic report. |
| 03 | **Reasoning-effort explorer** | The [reference explorer](../web/effort.html) shows documented API settings and versioned evidence, including both native Groq GPT-OSS models. Collect comparable quality, latency and usage measurements under the same workload; missing results are not rankings. |
| 04 | **AI plan and API cost comparison** | The [source-linked comparison](../web/plan-comparison.html) separates consumer plans from API fees and usage limits. Recheck and date-stamp changes; the bundled snapshot is not live pricing. |

## Later features

| # | Feature | What to add |
| --- | --- | --- |
| 05 | **Model price and release history** | Add models → Filters and catalogue tools keeps eight browser-local OpenRouter observations. It distinguishes first sightings, returning entries, possible omissions and feed outages. Other providers and authoritative release/delisting events are not covered. |
| 06 | **Personal AI budget planner** | The [monthly planner](../web/why-halo.html#budget-demo) compares paid-only and capped hybrid plans using entered prices, cache and currency assumptions. It does not read live prices or quotas; compare estimates against real billing separately. |
| 07 | **More reliable local-model recommendations** | Add models → Local model fit accepts manual RAM, dedicated VRAM and context. Shared or unclassified memory is not counted as VRAM. Verify the estimator and hardware detection on physical Windows hardware. |
| 08 | **Routing preferences and constraints** | Text runs honor privacy and allowance controls and show actual routing decisions, including candidates blocked by limits and genuine fallback. Low, Medium, and High are forwarded for Groq GPT-OSS 20B/120B only; support for other adapters and non-text routing remain open. |
| 09 | **Opt-in routing that learns from past runs** | [Opt-in learning](IMPLEMENTATION_PROGRESS.md) already records comparable local outcomes only when the exact Ollama name and digest match before and after a run. It does not record prompts or make extra inference calls. Verify it with a physical Ollama install; versioned cloud learning is not implemented. |
| 10 | **Usage dashboard and quota visibility** | History has retry-safe 7- and 30-day filters and a daily CSV. An explicit OpenRouter key check can report the provider’s current key limit and free-model request allowance when available. This is separate from provider-wide credits and billing; real credentials have not been tested. |
| 11 | **Reusable task templates** | Editable extraction and cited comparison templates have prompt fixtures and use the existing Workbench composer. Test actual output quality separately; inserting a draft does not validate the model’s response. |

## Explore before building

| # | Feature | What to consider |
| --- | --- | --- |
| 12 | **Community local-model onboarding** | [Desktop inventory](HALO_COMMUNITY_MODELS.md) already lists installed Ollama tags and lets users record a publisher label, source link, and optional license against an exact digest. The inventory does not download models or change routing eligibility. Physical verification and any separate install or execution approval flow remain open. |
| 13 | **Offline what-if simulator** | The [offline CLI](../tools/routing_what_if.py) already simulates quotas, failures and retries. The Harness page also compares hypothetical outcomes in the browser without touching actual quotas, history or provider connections. Real usage forecasting is out of scope. |
| 14 | **Access a saved account connection from Windows** | [Proposed device authorization](windows-saved-connection-decision.md) is documented but not implemented. Hosted saved connections and Windows Credential Manager remain separate. Decide whether to pilot pairing before building it; never export provider keys. |

## Model harness and Projects

| Area | Already shipped | Remaining |
| --- | --- | --- |
| Compatibility | Configured model names, catalogue declarations, recent exact-model answer-format evidence. | An explicit live capability probe with fixed benign input, clear provider and cost handling, and no silent fallback. Passing the answer format does not prove the model can use tools. |
| Controller | Scripted, bounded search/read/answer examples, including offline lookup and a pasted JSON action-sequence replay against one fictional source. No model API is tested by these trials. | Verify eligible model adapters on the same bounded tool contract before allowing live multi-model handoffs. |
| Projects and Git | Read-only text preview for an explicitly approved POSIX root; Git branch and HEAD metadata only. | Native Windows folder picker and equivalent safe file handling; verify both from the packaged app. No cloud upload, Git writes, or shell execution are enabled. |

## Release checks, not new features

- [ ] Verify hosted sign-up, verification and password-recovery email, deletion, and saved connections using current server settings. These flows have code in the repo; do not recreate them as roadmap features.
- [ ] Verify the owner/admin role setup and permissions in the deployed environment.
- [ ] Smoke-test Free Cloud and Strict Zero Cost, keyboard/mobile layout and Windows behavior. Record release-level security and reliability checks on the same commit.
- [ ] Record unfinished checks in the [implementation notes](IMPLEMENTATION_PROGRESS.md); do not move historical test counts into this roadmap.
