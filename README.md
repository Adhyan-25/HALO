# HALO

[🌐 Open HALO](https://halo-adhyan-25.vercel.app) · [⬇️ Download HALO for Windows](https://github.com/Adhyan-25/halo-adaptive-runtime/releases/latest/download/HALO.exe)

**HALO is an intelligent model-routing tool.** It brings locally installed models and cloud models into one workbench, then routes tasks to the most cost-effective eligible model. For complex requests, HALO can split work into steps, assess results, and escalate only when a step needs more capability. Compare routing policies and inspect model choices, token usage, estimated spend, and retries.

## Get started

- **Web:** Open [HALO](https://halo-adhyan-25.vercel.app) and choose Workbench.
- **Windows:** Download `HALO.exe` and open it. Python and Ollama are not bundled; install Ollama only if you want local inference.

In Workbench settings, enable models in the routing pool and connect provider API keys for cloud inference. HALO only uses connected, enabled models. Provider API billing and subscription plans are controlled by each provider. Use **Strict Zero Cost** to restrict routing to local models and verified free OpenRouter routes.

## How routing works

1. HALO estimates whether the request needs a plan or can go directly to an answer.
2. It ranks eligible models by published or configured API price, model limits, and routing history.
3. Each planned step uses a suitable low-cost model first. HALO checks the response against the task, retries when useful, and may escalate if issues remain.
4. HALO combines step results and records the trace and usage in local history.

Price and token allowances are estimates, not provider billing caps. OpenRouter catalogue prices describe OpenRouter endpoints only; they do not represent direct-provider prices or consumer subscriptions. Local inference has no API charge but uses your computer's resources. See [what Workbench Estimate can and cannot tell you](docs/WORKBENCH_ESTIMATES.md).

## Models and connections

The model picker includes installed Ollama models, manually configured model IDs, and a public OpenRouter catalogue that can be browsed without a key. The catalogue includes source and refresh status; missing or stale pricing is treated as unknown. Connecting a provider requires that provider's API key. HALO does not make generation calls just to browse the catalogue.

Supported cloud providers include OpenAI, Anthropic, Google Gemini, Groq, and OpenRouter. API keys are kept out of saved run traces. OpenRouter keys use the active browser session. See the [setup guide](https://halo-adhyan-25.vercel.app/guide) for connection details.

## Run from source

Requires Python 3.10 or newer for the local service.

```sh
git clone https://github.com/Adhyan-25/halo-adaptive-runtime.git
cd halo-adaptive-runtime
python app.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) if a browser tab does not open. The desktop app uses a bundled local service and WebView2. The hosted Web Workbench uses the shared browser routing engine and cannot access Ollama installed on a visitor's computer.

## Windows desktop build

On Windows x64, with Python 3.10 or newer:

```powershell
python -m venv .desktop-venv
.\.desktop-venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
.\.desktop-venv\Scripts\python.exe tools/build_desktop.py
```

The build writes `dist/HALO.exe`, a SHA-256 file, and third-party notices. The desktop app uses pywebview and Windows WebView2.

## Harness and Projects (first increment)

Open **Workbench → Add models → Check harness compatibility** to compare your configured model names with any available provider-declared structured-output evidence. The offline controller example tests a bounded search/read/answer loop on a sample only. **Live model controller runs, files sent to a model, and agent writes are not enabled.**

For explicitly approved POSIX local folders, see [HALO Projects](docs/HALO_PROJECTS.md). The browser preview reads only approved relative text files and local Git HEAD information; it does not run Git, write files, or upload a project. Windows native folder selection and reads are not implemented; they fail closed. A released executable still needs manual Windows/WebView2 testing.

## Verification checklist

- **Tested with fixtures:** Workbench routing explains observable eligibility, selected models, retries and genuine fallbacks without extra provider calls. The phone Workbench uses one header and a drawer; templates and estimates sit in Tools. Keyboard, layout and simulated OpenRouter/Gemini checks run without live credentials.
- **Packaged for Windows, not tested on a physical Windows machine:** the app icon is built from the same halo contour as the browser favicon. The desktop inventory reads Ollama tags and digests and records user-supplied labels; it does not install or enable models. Check desktop startup, icons, the local inventory, account links and updater on Windows/WebView2.
- **Implemented and fixture-tested, not checked with a live key:** History can request OpenRouter limits for the explicitly connected session/device key. The check sends no prompt, runs no model, and reports no account balance. Web-vault connections and unreported limits are not inferred.
- **Still needs live verification:** a signed-in session to send a short request through each saved OpenRouter/Gemini connection, and configured SMTP to exercise signup and recovery. Fixtures do not validate a live key or mailbox.
- **Not implemented:** using a web-account vault connection from the native Windows app. Windows still uses its own local credentials. See the [roadmap](docs/HALO_FEATURE_ROADMAP.md) for scope and release checks.

Run the credential-free public-page smoke check after changing the layout or navigation. With the Python Playwright package and Chromium installed:

```sh
python tests/browser_public_release.py
```

The check covers nine local copies of the public pages at three viewport sizes. It blocks external requests and stubs HALO’s API, so it does not verify hosted sign-in, desktop WebView2, live cloud inference, or provider charges. Verify the exact Vercel deployment and Windows release separately.

## Project layout

- `web/` — home page, Workbench, model catalogue, shared task router, guides, and settings.
- `api/relay.mjs` — hosted provider relay used by the Workbench.
- `app.py` and `providers.py` — local service, provider adapters, local model discovery, and run history.
- `desktop.py` — Windows desktop shell and local service lifecycle.
- `tools/build_desktop.py` — Windows executable build.

Local run history is stored in SQLite under `~/.relay-workbench/runs.sqlite3`; set `RELAY_DATA_DIR` to choose another location. The desktop WebView profile and preferences are stored separately from the executable.
