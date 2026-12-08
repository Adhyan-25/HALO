# HALO Desktop Updates Implementation Plan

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
