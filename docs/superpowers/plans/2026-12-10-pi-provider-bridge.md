# HALO Pi Provider Bridge Implementation Plan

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
