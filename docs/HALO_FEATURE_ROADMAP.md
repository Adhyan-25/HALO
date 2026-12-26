# HALO feature roadmap

Use the [current handoff](IMPLEMENTATION_PROGRESS.md#current-handoff) to see what is shipped, tested only, or blocked. This roadmap describes remaining work, not a release assertion. The [README](../README.md) is the user-facing guide.

## Start here

1. Verify the current Windows artifact and live web application separately, including guest chat, the local document editor and the reported OpenRouter rate-limit behavior. Record exact SHAs and what was only fixture-tested.
2. Start from current `main`, test through the actual entrypoint, and record the tested SHA. For owner-directed work, commit and push focused changes directly to `main`; use a branch or PR only when the owner asks for one.
3. Keep coding help, writing, study and everyday questions as the primary experience. Advanced tools should support that experience, not replace it. Expand Pi or project permissions only with an explicit, reviewed scope.

## Priority: developer validation and commercial direction

The December 2026 Startup Wars blueprint feedback identified the main gap as evidence of demand, not the technical prototype. The shipped Windows workbench, live web workbench, CLI, visible routing decisions and careful distinction between tested and untested behavior were strengths. The next release should make HALO easier for independent developers to evaluate and turn their experience into product decisions.

### P0 — Independent developer pilot

- [ ] Recruit five developers outside the project team for a seven-day hands-on pilot. Include developers already using local models, paid hosted models or both, and record their hardware and normal workflow.
- [ ] Prepare a short, reproducible onboarding path: install the Windows build or open the hosted workbench, connect a model, run a matched task in direct and Smart modes, then inspect **Worked for…**. Record the exact version and platform; collect installation errors and time to the first successful task.
- [ ] Add an opt-in, local-first feedback/export flow for pilot runs. Let users preview and remove fields before sharing; never automatically upload prompts, files, screenshots, credentials or provider keys. Record only consented observations such as route selected, elapsed time, estimated cost/usage, success or failure, retries and whether the routing view changed a decision. Clearly distinguish estimated from billed cost.
- [ ] Collect a brief baseline interview, usage notes and end-of-week feedback: what problem the developer actually had, whether the route trace helped them choose a model, whether they would keep using HALO, and what prevented adoption. Use anonymized summaries and direct quotes only with permission.
- [ ] Publish an evidence summary with participant count, dates, tested versions, tasks, observed outcomes and limitations. Separate synthetic benchmark results from real-user outcomes; report negative findings rather than selecting only successes. Completion criterion: five independent developers complete the pilot, with documented feedback and a prioritized follow-up list.

### P0 — Define the market and commercial model

- [ ] Make the initial target segment explicit: individual developers and small engineering teams who already spend on AI model access and need control over cost, latency and data exposure. Validate this description through pilot interviews; do not assume that all developers need HALO.
- [ ] Estimate the initial reachable market bottom-up using documented sources and stated assumptions. Start with the number of reachable qualified developers and teams, realistic adoption assumptions and willingness to pay; distinguish estimates from verified demand.
- [ ] Evaluate three clear commercial structures: a free local-first workbench with optional paid services, a paid per-seat plan, or transparent metered usage. Compare running costs, provider billing, support burden and willingness-to-pay interviews; select one initial commercial approach with the owner and document its rationale before implementing paid billing.
- [ ] Draft and test a simple pricing/positioning page once the model is selected. Clearly show what stays local/free, any optional paid capability, and whether model-provider charges are separate. Do not imply a price, revenue, customers or active paid tier before it is confirmed.

### P1 — Turn pilot evidence into engineering improvements

- [ ] Rank actual onboarding, routing, privacy and usability friction by frequency and severity, then implement the smallest meaningful fixes with reproducible regression tests. Preserve the existing local/cloud routing visibility and control boundaries.
- [ ] Re-run the relevant benchmark and pilot tasks after fixes, report comparable quality, latency, usage and cost measurements, and retain exact build identifiers. Avoid treating a speedup alone as evidence of demand.
- [ ] Update the public README, demo and future pitch with independently verified findings only after the pilot. Keep unsupported market size, adoption, revenue and performance hypotheses labeled as such.

## Workbench release order

Ship and verify each feature separately. After the integrated editor, prioritize persistent agent sessions with pause, resume and redirection. Next address model and hardware scheduling, then autonomous delegation. Follow with isolated Git worktrees for independent implementation, additional coding agent providers and remote control. Keep project access and command approvals explicit throughout.

## Magnitude local inference

Direct and Smart text requests can use an existing [Magnitude inference server](https://docs.magnitude.dev/api/overview) on this computer. Model discovery, exact-ID checks and local-only operation are implemented. The Windows installer also includes Magnitude for resident models and llama.cpp for disk-backed GGUF inference. Both offer automatic GPU use and a CPU-only choice. The SSD panel offers resumable GGUF downloads across all memory tiers. The Workbench picker can pin a RAM or SSD model for local Pi text tools. Remaining work includes measuring tool reliability and long tasks on more hardware and validating additional formats and architectures. Magnitude browser automation remains separate work.

## Smart routing milestones

The primary workflow starts with a plain task. Smart chooses among eligible models. Direct pins the chosen model. Project excerpts are an optional source workflow, with approval and citations scoped to that workflow.

1. **Delivered.** Prompt-only CLI commands use the shared Workbench router. Direct mode pins one model. During an interactive Smart run, /model changes upcoming stages and preserves the current run's results and budget.
2. **Smart assignment by work type.** The [shared text router](SMART_ASSIGNMENTS.md) splits ordered requests or uses a bounded model plan. Per-model preferences and a small set of measured results can move a specialist ahead of cheaper candidates. Existing context, response-format and cost ordering breaks ties. A live local Qwen3 and Gemini run completed two different parts of one request. Broader model coverage and repeated quality measurements remain open.
   Independent text steps can now [run in pairs](SMART_ASSIGNMENTS.md#parallel-text-steps) on different providers, with shared limits and sequential reviews. Live CLI verification covered local Ollama plus Gemini. Same-provider concurrency and concurrent Pi sessions remain deferred.
3. **Implemented and tested offline.** Planned adaptive Smart runs can restart an unfinished text stage on another eligible model after a recognized output cutoff, context limit or rate limit. Completed handoffs survive. Direct and manual pins never transfer. Unknown usage blocks more cloud requests, and an OpenRouter throttle stops the run. See the [supported signals and verification limits](IMPLEMENTATION_PROGRESS.md#smart-continuation).

4. **Implemented in source and tested offline.** [Local Pi execution](IMPLEMENTATION_PROGRESS.md#local-pi-execution) adds an opt-in calculator to direct and Smart stages in Desktop and the CLI. Smart can move completed handoffs between eligible local models. Live tool sessions stay on one model.
5. **Local multimodal Pi.** Desktop and the CLI support selected images and bounded text reading and search. Desktop also accepts extracted text from searchable PDFs and collections. The CLI accepts one image and one text file together. Models must declare native tools and, for images, vision. No implicit cloud fallback.
6. **Next verification.** Exercise image interpretation, document reads, native calculator calls and cutoff recovery on physical Windows with exact model tags and digests. Evaluate additional tools and cloud execution separately with explicit permissions, per-call accounting and provider-specific evidence.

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
| 14 | **Access a saved account connection from Windows** | Desktop pairing remains proposed and is not implemented. A separate CLI pairing pilot exists in source but is disabled; its npm publication is pending. Do not infer Windows Desktop key access. Hosted saved connections and Windows Credential Manager remain separate. See the [device authorization decision](windows-saved-connection-decision.md); never export provider keys. |

## Model harness and Projects

| Area | Already shipped | Remaining |
| --- | --- | --- |
| Compatibility | Configured model names, catalogue declarations, recent exact-model answer-format evidence. | An explicit live capability probe with fixed benign input, clear provider and cost handling, and no silent fallback. Passing the answer format does not prove the model can use tools. |
| Controller | Scripted, bounded search/read/answer examples, including offline lookup and a pasted JSON action-sequence replay against one fictional source. No model API is tested by these trials. | Verify eligible model adapters on the same bounded tool contract before allowing live multi-model handoffs. |
| Projects and Git | POSIX read-only preview and [Windows project tools](HALO_PROJECTS.md) with per-action approval for file access, edits and developer commands. | Verify additional project types and packaged Windows environments. |

## Release checks, not new features

- [ ] Verify hosted sign-up, verification and password-recovery email, deletion, and saved connections using current server settings. These flows have code in the repo; do not recreate them as roadmap features.
- [ ] Verify the owner/admin role setup and permissions in the deployed environment.
- [ ] Smoke-test Free Cloud and Strict Zero Cost, keyboard/mobile layout and Windows behavior. Record release-level security and reliability checks on the same commit.
- [ ] Record unfinished checks in the [implementation notes](IMPLEMENTATION_PROGRESS.md); do not move historical test counts into this roadmap.
