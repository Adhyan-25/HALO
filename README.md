# HALO — Hybrid Adaptive Local-first Orchestration

[🌐 Visit HALO](https://relay-adaptive-runtime.vercel.app) · [⬇️ Download HALO for Windows](https://github.com/Adhyan-25/HALO/releases/download/desktop-v0.2.0/HALO.exe)

**HALO is a local-first workbench for finding out when a smaller model is enough.** It breaks a workflow into steps, picks a model for each step, checks the output, and escalates when a check fails. The first workflow turns source notes into a short, cited brief.

HALO is the new name for Relay. The GitHub repository and Vercel project are renamed; the existing website URL, local data folders, API routes and storage keys remain in place for compatibility.

The question HALO is built to answer: **Can adaptive routing reduce cloud usage while still completing the same task?** The workbench lets you run identical inputs through three policies and see the result, cloud tokens, local inference time, and the reason for each routing decision.

## Download for Windows

**[Download HALO.exe](https://github.com/Adhyan-25/halo-adaptive-runtime/releases/latest/download/HALO.exe)** · [Setup guide: GUI and command line](https://relay-adaptive-runtime.vercel.app/guide) · [Release notes and checksums](https://github.com/Adhyan-25/halo-adaptive-runtime/releases/latest)

Download the executable, keep it in a folder of your choice, and double-click it. HALO opens the Workbench in its own desktop window. Python, the server, and the interface are bundled: no Git, terminal commands, Python installation, or package installation is needed to run the app. Closing the window shuts down its server. Opening it again restores saved history and preferences. You can create a Windows shortcut to the executable.

This portable preview targets Windows 10/11 x64. It uses [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/), normally present on current Windows installations. The complete setup guide is bundled with the executable and available from Settings. If the window cannot start, Relay offers to open a persistent offline copy in your browser, including WebView2 installation and troubleshooting. The executable is unsigned; publisher signing and an installer are still planned. Built-in update checks and user-controlled installation are available from v0.3.0. Downloads are public and do not require a GitHub account. HALO checks for desktop updates on startup; use Updates to check manually or install and restart.

Demo mode works without credentials or model downloads. For real inference, connect a cloud API key in Settings, or install [Ollama](https://ollama.com/) and download a model separately. Relay discovers an installed Ollama model when it starts. Model weights are not bundled with Relay.

Prefer a browser? Open [HALO Web Studio (legacy Relay URL)](https://relay-adaptive-runtime.vercel.app/workbench).

## Try your first task

The home page has a retro routing console, a Windows download button, and a desktop feature sheet. Choose **Adaptive** or **Local only** and press **Dispatch** to see a simulated retry. Open the **Workbench** tab to run tasks, view history, and compare policies. The Workbench is also available directly at `/workbench`; the full guide is at `/guide`. Motion follows your device's reduced-motion preference.

1. Open the Workbench, leave the demo model selected, and expand **Try an example** or enter your own task. Click **Source notes** to add or edit the supporting facts; collapsing it keeps your notes. HALO assigns source IDs automatically.
2. Click **Run task** to read your brief. Expand **How this ran** for models, prompts, routing reasons, validation results, and usage.
3. Open **Settings → Compare policies** to run the same goal, notes, and per-policy budget through adaptive, selected-model-only, and fallback-model-only routing.
4. Open **History** to revisit saved runs and their traces.

## How the workflow works

| Step | What HALO does |
| --- | --- |
| Prepare | Splits and ranks source notes against the goal. At most five candidate excerpts enter the first model prompt. |
| Extract | Selects up to three cited excerpts. HALO checks that required source IDs appear and their quotes match the original text exactly. |
| Compose | Passes only the selected excerpts to the next stage. A single excerpt can be formatted directly without a second model call. |
| Validate and retry | Rejects malformed JSON, unknown or duplicate source IDs, altered quotes, and missing required evidence. An adaptive retry includes the failed check and relevant excerpts. |
| Record | Saves prompts, routing reasons, validation outcomes, token usage where reported, and elapsed time in a local SQLite database. |

Adaptive starts with the local model by default and allows at most one attempt on each tier per stage. Recent results for the same stage and input complexity can make HALO try cloud first when local has repeatedly failed. Local-only and cloud-only provide comparison baselines. The current router uses explicit rules and recorded outcomes.

### What the demo showed

One verified run used three incident notes. The simulated local composer deliberately dropped one citation so the retry path could be observed.

| Policy | Outcome | Estimated cloud tokens |
| --- | --- | ---: |
| Adaptive | Completed after one rejected local attempt and a cloud retry | 187 |
| Local only | Failed the required citation check | 0 |
| Strong only | Completed using the simulated cloud model | 341 |

The counts describe this simulated fixture. Live benchmarks are still needed to tell whether the routing policy saves money or time across real tasks. Compare completion alongside token usage because a failed run and a completed brief deliver different outcomes.

## Hosted Web Studio

Open [HALO Web Studio (legacy Relay URL)](https://relay-adaptive-runtime.vercel.app/workbench) in a browser. The landing page and Workbench share the retro theme.

- Click the model name to search all models or filter the list. Expand **About this model** for descriptions and catalog rates. Locked entries open the provider dialog with a link to create your API key.
- Open **Settings** to choose a fallback model, change the routing policy, manage provider keys, and compare policies. Under **Usage & limits**, expand **Custom allowance** for the slider and exact limit. Preferences are saved in this browser.
- **% left** appears only for a policy that can call a real cloud model. It shows the current task allowance remaining, updates after provider responses, and stays unknown when usage is incomplete. Exact token controls live in Settings. Provider account quotas are separate.
- Groq, Gemini, OpenRouter, Anthropic Claude and OpenAI are supported. Free-tier eligibility depends on the provider, account and selected model. A key is required for real cloud inference. Simulators work immediately without credentials.
- **Save & unlock** saves a key without calling the provider. **Test & unlock** makes a small live request and may be billed.
- Keys use tab session storage by default. Persistent browser storage is an explicit opt-in. Keys and selected excerpts pass through Relay's stateless server function to the provider. Keys are excluded from saved run traces.
- All real cloud calls, including a cloud model in the Primary slot, count toward the per-workflow cloud-token allowance. Comparisons apply that allowance separately to each policy. Unknown usage stays unknown and stops further cloud calls within that workflow.
- The browser stores recent runs and routing outcomes. Outcomes are matched to the selected model pair. Mixed simulated/live runs fail rather than certify a live result from a simulator.
- Cost estimates use the catalog's approximate rates when known and matched to the chosen model. Missing rates and account billing details remain unpriced. The token allowance is an application estimate, not a provider billing cap.

### Run from source (for development)

Requires Python 3.10 or newer. The browser server uses Python's standard library; no packages are needed for Demo mode.

```sh
git clone https://github.com/Adhyan-25/halo-adaptive-runtime.git
cd relay-adaptive-runtime
python app.py
```

Open [Relay on localhost](http://127.0.0.1:8765/) if the browser does not open. On Windows, you can also double-click **Start Relay.cmd**. Use `--no-browser` to skip opening a tab, or `--port 8766` if port 8765 is occupied.

Local Ollama is available in the model picker after discovery. Use an installed model suitable for JSON output. If GPU loading fails, launch the source server with `python app.py --cpu`. For the desktop app, set `RELAY_OLLAMA_CPU=1` in its environment before launching.

Local Python also accepts `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY` and `OPENROUTER_API_KEY` in its environment. Hosted Web Studio requires each visitor's own key. A desktop AI subscription and the provider's API billing are separate.

### Build the Windows executable

On Windows x64, create an isolated build environment with 64-bit Python 3.10 or newer:

```powershell
python -m venv .desktop-venv
.\.desktop-venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
.\.desktop-venv\Scripts\python.exe tools/build_desktop.py
```

The output is `dist/HALO.exe`, `dist/SHA256SUMS.txt`, and `dist/Third-Party-Notices.txt`. The build includes the runtime, assets, offline guide, and dependency notices in one executable. It uses pywebview with Windows WebView2 and PyInstaller. The **Build Windows desktop app** GitHub Actions workflow checks cloud-usage accounting and Windows port exclusivity before building artifacts manually or for `desktop-v*` tags. A desktop-v* tag matching app_version.py builds and publishes the executable, checksum, and notices automatically. Increment the version for every release; never replace an existing version to ship an update.

The first desktop package was launched from a folder outside the repository. Its native window completed a Demo workflow, and saved history was checked after restarting. This was checked on the development computer; a clean Windows installation still needs release validation.

### Deploy to Vercel

`vercel.json` serves the `web/` directory and the `api/relay.mjs` Node function. The function forwards a single model-stage request to a fixed official provider endpoint. The browser handles the workflow, validation, admission budget and run history. The hosted app cannot reach Ollama on a visitor's machine. Use the desktop app for that.

## What's implemented

- A portable Windows desktop app with a bundled Python runtime and native window, alongside the source server and Vercel-hosted Web Studio.
- A full setup guide with graphical and PowerShell paths, bundled offline help, Windows download controls, and GitHub star links.
- Source-link previews show the destination and note excerpt without fetching the linked page. Ctrl/⌘+Enter runs a task, popovers dismiss on Escape or outside clicks, and Copy prevents duplicate clicks while copying.
- A cited brief workflow, compact model handoffs, deterministic validation, bounded retries, and outcome-informed routing.
- Demo, Ollama, OpenAI, Claude, Gemini, Groq and OpenRouter adapters. Live provider errors appear in the trace and HTTP 429 responses apply a cooldown.
- Per-run token allowances, optional estimated cloud spend, and a side-by-side policy comparison.
- SQLite run history. Desktop and narrow mobile layouts were checked in Edge, including the demo, benchmark, and saved trace.

The current workflow produces an extractive brief from input notes. Its checks establish source and quote fidelity. They cannot establish that the notes themselves are true or measure whether the brief contains the best evidence for the goal.

## What's next

| Priority | Work | What done looks like |
| --- | --- | --- |
| 1 | Validate live providers | Complete the same fixture on a practical local model and a configured cloud model, and confirm provider usage matches the trace. |
| 2 | Expand regression coverage and build a repeatable benchmark | Usage accounting and Windows port binding have regression checks. Add workflow validation, escalation, and budget-admission coverage, then compare repeated live runs on completion, latency, cloud usage, and local resource cost. |
| 3 | Improve routing and context selection | Keep history per model and task type. Measure how much context can be removed while preserving source fidelity, and account for speed, cost, and observed success when choosing a model. |
| 4 | Expand workflows and scheduling | Introduce a second well-scoped workflow, explicit dependencies, and provider quota tracking once the first workflow has reliable live benchmarks. |
| 5 | Desktop distribution | Validate on clean Windows machines, sign releases, add an installer and update delivery, and package other platforms. |

## Project map and local data

| File | Responsibility |
| --- | --- |
| [app.py](app.py) | Local HTTP server, run and comparison endpoints, SQLite history, and cost estimates. |
| [desktop.py](desktop.py) | Windows app window, persistent WebView profile, single-instance handling, and bundled server lifecycle. |
| [tools/build_desktop.py](tools/build_desktop.py) | Windows executable, app icon, third-party notices, and checksum generation. |
| [web/guide.html](web/guide.html) | Customer setup, GUI/PowerShell instructions, model connections, and troubleshooting; also bundled for offline reading. |
| [web/cloud-usage.js](web/cloud-usage.js) | Policy-aware visibility and honest percentage presentation for cloud usage. |
| [tests/](tests/) | Cloud usage edge cases and exclusive Windows socket binding. |
| [runtime.py](runtime.py) | Workflow stages, prompt assembly, evidence checks, routing, and token budget. |
| [providers.py](providers.py) | Demo responses, Ollama discovery and inference, and cloud provider adapters. |
| [web/](web/) | Workbench, run history, provider status, and benchmark views. |

Desktop and source-server run records, prompts, and selected excerpts are stored in `~/.relay-workbench/runs.sqlite3`. Set `RELAY_DATA_DIR` to put the database elsewhere. The Workbench keeps its most recent 50 runs and preferences in its browser profile; the desktop profile is `%LOCALAPPDATA%\Relay\WebView`. Desktop startup errors are logged to `%LOCALAPPDATA%\Relay\desktop.log`, and a persistent copy of the guide is saved to `%LOCALAPPDATA%\Relay\Help\guide.html`. The server binds only to `127.0.0.1`; the desktop app uses port 18765 and takes an exclusive Windows socket so a second server cannot share its port.

Cloud keys entered in Settings use session storage by default; remembering them is an explicit option in the provider dialog. Environment keys stay in the local server. Local cloud requests go from the bundled server directly to the chosen provider. Run traces exclude API keys. Moving or replacing the executable preserves data because the data folders are separate. Deleting the executable does not delete your history.
