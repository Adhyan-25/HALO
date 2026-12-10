# HALO delivery

For HALO changes, the owner expects delivery to both the production website and the Windows desktop app unless the current request says otherwise. Ship both from the same source commit on `main`. The Windows workflow publishes a versioned GitHub Release with `HALO.exe`, its checksum, and third-party notices. Confirm both release outcomes before reporting them as complete.

## Before editing code

Use the `ponytail` skill if it is available to identify the smallest complete change. Otherwise, apply the same principle: inspect what the change touches, reuse existing code where it fits, and avoid unrelated refactors or dependencies. Keep necessary tests, validation, accessibility, and security checks.
