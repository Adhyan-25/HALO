# HALO Pi harness preview

This developer-only preview uses [Pi Agent Core](https://github.com/earendil-works/pi/tree/main/packages/agent) for the model and tool loop. Dependencies are pinned to 1.9.0. Pi's MIT license applies to Pi; this does not change HALO's licensing.

HALO supplies a model/transport interface, an allowlist of approved excerpts and a small tool registry. The Pi loop pairs each tool call with its result. The only registered tools read an explicitly approved excerpt by ID or return a unified diff for review. The model cannot create an approval, apply edits, run shell commands or access arbitrary project files. HALO caps model calls, context bytes, tool calls and proposal size. The preview does not load Pi's normal CLI configuration, built-in tools, skills, extensions or account credentials.

The offline fixture demonstrates this path:

1. An injected fixture model asks Pi for an approved excerpt, then returns a draft diff.
2. The operator saves the exact proposed diff and runs the [HALO patch preview](../../docs/HALO_PATCH_REPLAY.md).
3. Only an explicit approval of that exact preview lets HALO stage the patch in a separate scratch Git working tree.

From this directory, with Node 22.19+:

```sh
npm ci --ignore-scripts
npm test
```

The full offline approval fixture also needs POSIX, Git and Python 3.10+. This is not connected to the public Workbench or Windows EXE. A live provider bridge, consent-aware model handoffs, image/document support and a sandboxed named-test runner are separate work. No credentials, provider calls, or production setup are needed for these tests.
