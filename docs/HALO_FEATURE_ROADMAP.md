# HALO feature roadmap

This is the list of things left to build or improve. Fully implemented features already present on [`main` at `b63f048`](https://github.com/Adhyan-25/HALO/tree/b63f048633a9d1679e0dffaca8a68d11c2c8cf2b) are not listed as new work. Where a feature is partly built, the item below describes only the remaining gap. See the [README](../README.md) for current capabilities and the [implementation notes](IMPLEMENTATION_PROGRESS.md) for previous checks.

## Latest verified baseline

[Web production](https://halo-adhyan-25.vercel.app/) and [Windows v0.3.61](https://github.com/Adhyan-25/HALO/releases/tag/desktop-v0.3.61) were verified against [the same main commit](https://github.com/Adhyan-25/HALO/commit/2b511348f98e7b92ab7968311c445c36d9471b02). This confirms deployment and packaging, not a physical Windows run or live provider integration.

## Progress snapshot — December 10, 2026

Counting the numbered roadmap and the three Model harness and Projects areas, there are **18 outstanding items** after adding the Coding Router: **16 have a working foundation on main**, **1 has a draft prototype only** (Windows account pairing), and **1 is planned** (Coding Router). No row in this remaining-work list is closed end-to-end. This isn't a count of the whole product: the roadmap intentionally leaves out features that have already shipped.

Recent Windows releases include the terminal-style **home demo** (not the Workbench trace yet), hardware scan, admin navigation gating, and the Qwen greeting fix. [Windows v0.3.72](https://github.com/Adhyan-25/HALO/releases/tag/desktop-v0.3.72) corresponds to [`dd1af7e`](https://github.com/Adhyan-25/HALO/commit/dd1af7e4859411bc3fa9f8493c1f4187d2c0c79e); packaging and the installer checksum were verified. Do not assume that release is on Vercel production. The Workbench terminal trace ([#61](https://github.com/Adhyan-25/HALO/pull/61)), Apple-inspired polish ([#58](https://github.com/Adhyan-25/HALO/pull/58), [#60](https://github.com/Adhyan-25/HALO/pull/60)), saved OpenRouter reconnect ([#54](https://github.com/Adhyan-25/HALO/pull/54)), and Windows identity pairing ([#55](https://github.com/Adhyan-25/HALO/pull/55)) are not counted as shipped.

## Start here: integrate and verify

1. Inventory the intended PRs, branches, and unpushed Codex work. In particular, locate existing work on the reasoning-effort explorer and API/subscription comparison before rebuilding either.
2. Review and merge the intended changes into `main`, then verify that Vercel deployed that exact commit to production. Smoke-test the changed web and Windows flows and record the commit, checks and gaps. Coordinate with the maintainer because pushes to `main` also trigger the Windows release workflow.
3. Recheck features previously marked complete against their original acceptance criteria on the current release. If a required behavior or platform has not been verified, record that gap. A green test suite is not a production check.

## Next features

| # | Feature | What to add |
| --- | --- | --- |
| 01 | **Pre-run cost and context check** | The Workbench already has an estimate-only preflight for text routes. [Provider estimate sources and unknowns are documented](WORKBENCH_ESTIMATES.md). Verify the Estimate interaction on a real Windows/WebView2 install. |
| 02 | **Repeatable workflow benchmark** | The [offline replay](../tools/workflow_benchmark.py) already compares local-first and cloud-only on ten synthetic briefs. The Harness page shows the versioned replay, including paired citation outcomes, stop reasons, and an offline CSV download. Live quality, latency, and billing evidence remain unmeasured; keep that future work separate from the synthetic report. |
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
| 14 | **Access a saved account connection from Windows** | [Draft identity-only prototype](https://github.com/Adhyan-25/HALO/pull/55) tests the pairing contract without enabling live sign-in. Hosted saved connections and Windows Credential Manager remain separate. Build and verify the hosted/native pairing flow separately from any provider grant. Never export provider keys. |
| 15 | **HALO Coding Router for Codex and Claude Code** | Planned. Expose selective repository context and explicit per-step model routing through a portable skill and an opt-in, read-only local MCP tool. See the proposal below. |

## Model harness and Projects

| Area | Already shipped | Remaining |
| --- | --- | --- |
| Compatibility | Configured model names, catalogue declarations, recent exact-model answer-format evidence. | An explicit live capability probe with fixed benign input, clear provider and cost handling, and no silent fallback. Passing the answer format does not prove the model can use tools. |
| Controller | Scripted, bounded search/read/answer examples, including offline lookup and a pasted JSON action-sequence replay against one fictional source. No model API is tested by these trials. | Verify eligible model adapters on the same bounded tool contract before allowing live multi-model handoffs. |
| Projects and Git | Read-only text preview for an explicitly approved POSIX root; Git branch and HEAD metadata only. | Native Windows folder picker and equivalent safe file handling; verify both from the packaged app. No cloud upload, Git writes, or shell execution are enabled. |

## Planned: HALO Coding Router

- **Start with selective context.** Search the approved workspace by path or symbol, read bounded snippets, and keep source paths and line ranges in any handoff. Summaries should be reversible: retrieve the supporting excerpt when it matters. See [Headroom’s compression and retrieval](https://github.com/headroomlabs-ai/headroom/blob/main/docs/content/docs/mcp.mdx) for a reference; do not install a global proxy or send whole repositories by default.
- **Route steps, not the whole session.** For an explicit coding task, select models for discovery, implementation, or review based on capabilities, measured quality, cost, and privacy. Use supported [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents), [Claude Code subagents](https://code.claude.com/docs/en/sub-agents), or a deliberately configured HALO provider. Keep the parent model unchanged, show the chosen model and reason, and never upload private code or silently switch paid providers.
- **Pilot safely.** Start with the existing bounded read-only harness; no shell, writes, secrets, or external code uploads from the tool. Test on fixtures first, then compare task success, input tokens, latency, and cost against the same single-model and fallback-only baselines. [OmniRoute](https://github.com/cheaper-inference/OmniRoute) already supports routing, compression, and handoffs, so measure the value of visible, deliberate step-level routing rather than claiming exclusivity.

## Release checks, not new features

- [ ] Verify hosted sign-up, verification and password-recovery email, deletion, and saved connections using current server settings. These flows have code in the repo; do not recreate them as roadmap features.
- [ ] Verify the owner/admin role setup and permissions in the deployed environment.
- [ ] Smoke-test Free Cloud and Strict Zero Cost, keyboard/mobile layout and Windows behavior. Record release-level security and reliability checks on the same commit.
- [ ] Record unfinished checks in the [implementation notes](IMPLEMENTATION_PROGRESS.md); do not move historical test counts into this roadmap.
