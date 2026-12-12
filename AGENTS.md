# HALO repository instructions

[CLAUDE.md](CLAUDE.md) is the onboarding entry point, with setup and test commands for all contributors. [Current implementation status](docs/IMPLEMENTATION_PROGRESS.md#current-handoff) records what is shipped, what is partially implemented, how it was verified, and what comes next. Update that log with behavior-changing PRs; keep product usage in the [README](README.md) and longer-term plans in the [roadmap](docs/HALO_FEATURE_ROADMAP.md).

## Keep changes focused

- HALO is a general-purpose assistant. Keep everyday chat and model choice clear; place experiments and advanced controls out of the default path.
- A plain task is the default Smart routing input in Workbench and the CLI. Keep that path usable with zero files, excerpts, or citation tokens. Apply excerpt approval and citation validation only when the caller explicitly opts into project or source context.
- Keep Smart routing, model selection, and handoffs in the shared Workbench router. Treat citation metrics from source workflows as evidence for those workflows. Use a prompt-only fixture when verifying general routing behavior.
- Use the `ponytail` skill if available. Otherwise, inspect what the change touches, reuse existing code, and avoid unrelated refactors or dependencies. Keep necessary tests, validation, accessibility, and security checks.
- Use synthetic prompts, files, and provider fixtures. Follow the owner's requested delivery path: when the owner explicitly asks for a direct merge, commit and push the focused change to `main` without opening a pull request; otherwise use a feature branch and pull request. Never commit credentials, local user data, or private machine paths. Preserve Incognito, explicit cloud selection, Strict Zero Cost, and approval for document edits.

## Verify and deliver

- Start from current `main`. Verify the changed feature and relevant regressions before delivery. Open or merge a pull request only when that is the owner's requested path. Record gaps such as a missing live provider check instead of inferring success from fixtures.
- For product changes, the normal delivery targets are the hosted app and Windows desktop, unless the maintainer narrows the scope. When releasing both together, use the same reviewed source commit. Direct-to-`main` commits are authorized when the owner explicitly requests them. Do not publish, deploy, release, or change access without the required owner approval.
- Check the exact GitHub source, hosted deployment, Pages preview, and Windows artifact separately. Pages is a preview, not the hosted app. Check the versioned Windows release’s `HALO.exe`, SHA-256, and third-party notices; that does not substitute for a physical Windows smoke test. Documentation-only PRs do not require a manual deployment.
