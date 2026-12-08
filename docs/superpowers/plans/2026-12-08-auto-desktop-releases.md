# Automatic Desktop Releases Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Publish a versioned Windows EXE after each successful `main` update so installed HALO Desktop builds can find it through the existing updater.

**Architecture:** Extend the current GitHub Actions desktop workflow to calculate a monotonically increasing patch version and publish a stable GitHub release on pushes to `main`. Inject that build version into the packaged runtime without changing the checked-in fallback version used for local builds.

**Tech Stack:** GitHub Actions, PowerShell, GitHub CLI, Python, PyInstaller.

**Spec:** `docs/superpowers/specs/2026-12-08-auto-desktop-releases.md`

## Global Constraints

- Existing desktop updater uses stable `desktop-vX.Y.Z` releases and a `HALO.exe` asset.
- No automatic app restart or update installation.
- Only committed changes on `main` ship in automatic builds.
- Keep `workflow_dispatch` artifact-only behavior.

## Review Focus

- First release or missing stable release falls back to `app_version.py` before incrementing the patch.
- `0.3.9` increments numerically to `0.3.10`.
- Manual dispatch does not publish a stable release.
- Packaged executable reports the generated version, not the static local fallback.
- Failed CI checks never publish the release.

## File Map

- `.github/workflows/desktop.yml`: trigger on `main`, compute release version, and publish after successful packaging.
- `tools/build_desktop.py`: inject an optional workflow version into the packaged `app_version.VERSION` at startup.
- `docs/superpowers/specs/2026-12-08-auto-desktop-releases.md`: selected release policy and constraints.

## Tasks

### 1. Embed generated build version

- [ ] In `tools/build_desktop.py`, read `HALO_DESKTOP_VERSION` when present; otherwise preserve the existing `app_version.py` version.
- [ ] Write a PyInstaller runtime hook in `build/desktop` that assigns the selected version to `app_version.VERSION` before `desktop.py` imports it.
- [ ] Pass that hook to PyInstaller and use the selected version for Windows version metadata.

### 2. Publish on `main` updates

- [ ] Add `push.branches: [main]` while retaining `workflow_dispatch` and existing tag builds.
- [ ] On `main` pushes, find the highest stable desktop version from GitHub releases, increment its patch (or use the checked-in version as the base), and export it as `HALO_DESKTOP_VERSION`.
- [ ] After existing checks and packaging pass, create a stable `desktop-v<version>` release targeted at the triggering commit and attach the EXE, checksum, and notices with generated release notes.
- [ ] Keep manual dispatch as artifact-only; keep tag builds validating that the tag matches the checked-in version.
- [ ] Confirm release creation is serialized so rapid pushes do not calculate the same next version.

## Verification

- Let the existing workflow's unit and frontend checks gate a real `main` release.
- Inspect the published release version, asset digest, and installed version shown by the desktop updater.
- Do not run a local build unless available on Windows x64; the GitHub Windows runner is the release builder.
