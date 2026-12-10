# HALO Pi harness preview

This developer-only preview uses [Pi Agent Core](https://github.com/earendil-works/pi/tree/main/packages/agent) for the model and tool loop. Dependencies are pinned to 1.9.0. Pi's MIT license applies to Pi; this does not change HALO's licensing. [PI-LICENSE](PI-LICENSE) is copied from [Pi’s v1.9.0 source](https://github.com/earendil-works/pi/blob/1a6ac0bd5f435e21e35f1f9314ac24765664820d/LICENSE) because some npm tarballs omit it.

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

The full offline approval fixture also needs POSIX, Git and Python 3.10+. This fixture is separate from the opt-in document editor below. General model handoffs and a sandboxed named-test runner are not included. No credentials, provider calls, or production setup are needed for these tests.

## Opt-in document-edit Workbench

The opt-in local preview handles **one UTF-8 TXT or Markdown attachment up to 2 KB**. It sends the attachment only to the model you pick, shows the original and proposed text, and downloads an edited copy only when you click. It does not overwrite the file, retain the edit in HALO history, or edit PDFs, Word documents or images.

1. From the repository root: `npm ci --prefix tools/pi-harness --ignore-scripts` (Node 22.19+).
2. Start the local source app with `HALO_PI_DOCUMENT_PREVIEW=1 python app.py`. In PowerShell, set `$env:HALO_PI_DOCUMENT_PREVIEW="1"` first, then run `python app.py`.
3. Pick an installed Ollama model with verified tool support from the normal chat model menu. You may instead select Gemini 3.5 Flash-Lite with a connected key, cloud use allowed and explicit consent before sending. If HALO has not yet listed this Gemini model, add its exact identifier `gemini-3.5-flash-lite` from Advanced model settings. Choose **+ → Attach files**, pick **Edit document**, and describe the change.
4. Check the preview, then choose **Download edited copy**.

The Python host passes only this task, attachment, and selected provider to Pi over private standard input. Ollama uses the [native tool protocol](https://docs.ollama.com/capabilities/tool-calling) on loopback, with an exact local model tag, tools capability and stable digest. Gemini uses the [native function-calling protocol](https://ai.google.dev/gemini-api/docs/function-calling) with explicit consent, never as fallback. Standard Windows releases and the hosted Workbench do not include this preview.

### Private Windows preview artifact
The **Build private Windows Pi preview** workflow runs on pull requests that change the preview, or can be run manually once available on the default branch. It packages the pinned Pi modules and the build runner's Node executable in a separate artifact; it does not publish a release. The normal Windows release workflow excludes these files.

On the test PC, quit any existing HALO instance. Extract the artifact, verify its SHA-256, then launch the preview from PowerShell with:

```powershell
$env:HALO_PI_DOCUMENT_PREVIEW = "1"
Start-Process .\HALO.exe
```

The flag is scoped to this PowerShell session and its children. Ordinary launches leave the editor off. The preview executable uses only its own bundled Node; it does not require Node or npm on the test PC. Do not turn off Windows protections to run it.


Verification:
- `npm test --prefix tools/pi-harness` exercises the actual Pi agent and wire fixtures for Ollama and Gemini, including the same attached Markdown edit.
- `PYTHONPATH=. python tests/browser_pi_document_endpoint.py` checks the complete Workbench → Python → Pi process → simulated Ollama → edited download path. Use this only when the test machine's port 11434 is free; do not stop a real Ollama instance for this test.
- No live Gemini API call is made by the tests.

### Guided local edit for Qwen3 4B

A real Qwen3 4B probe could call one read tool, but did not reliably finish a native two-tool edit. The document-only preview therefore uses a clearly labeled guided edit for this exact local model: HALO supplies the one approved attachment to a single structured Ollama call and verifies the returned draft. This is not a native Pi tool-call success or a claim of broader model capabilities. Other eligible models continue through their Pi tool transport. This route does not change the underlying model, send it other files, or apply edits automatically.
