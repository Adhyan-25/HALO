# Automatic Desktop Releases

## Intent

Make desktop users receive the same committed product changes that ship from the website without requiring a separate manual EXE build or release request.

## Goals

- Every successful push to `main` runs the existing Windows packaging workflow after its current checks pass.
- A successful package is published as a new stable `desktop-vMAJOR.MINOR.PATCH` GitHub release so the existing desktop updater can discover it.
- The release version increases monotonically from the newest stable desktop release and is embedded in the executable.
- The updater continues to let the user choose when to download and restart; a release must never close an active app without consent.
- Manual workflow dispatch remains useful for producing a downloadable artifact without publishing a release.

## Non-goals

- Streaming the live Vercel UI into the EXE. The desktop app keeps its bundled frontend and local Python backend.
- Installing an update or restarting the app automatically.
- Shipping uncommitted workspace changes. Only commits on `main` enter an automated release.

## Approaches

1. **Publish an EXE for each `main` push (selected).** Reuse the Windows release workflow, derive a unique patch version, embed it during packaging, and publish the executable as a stable GitHub release. This preserves the standalone app and existing updater flow; Windows build/check time is the cost.
2. **Load the hosted Vercel UI inside the EXE.** This makes frontend changes visible immediately, but couples remote UI deployments to the locally hosted API, requires cross-origin protections, and can create frontend/backend version mismatches.
3. **Keep manual desktop releases.** This is the current behavior and requires a separate release action each time, so it does not meet the request.

## Product behavior

After a successful website code push to `main`, GitHub Actions publishes the matching desktop build with a new version. The installed app checks on startup and reports the available version. Users install it from the existing Updates screen when ready.

## Constraints

- Existing local API and bundled web UI remain packaged together.
- Releases use the updater's existing stable `desktop-vX.Y.Z` tag convention and verified `HALO.exe` asset.
- Existing CI checks must pass before the release is published.
- Current uncommitted workspace changes remain outside the automated release until committed and pushed to `main`.
