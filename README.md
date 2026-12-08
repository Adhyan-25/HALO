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

Price and token allowances are estimates, not provider billing caps. OpenRouter catalogue prices describe OpenRouter endpoints only; they do not represent direct-provider prices or consumer subscriptions. Local inference has no API charge but uses your computer's resources.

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

## Project layout

- `web/` — home page, Workbench, model catalogue, shared task router, guides, and settings.
- `api/relay.mjs` — hosted provider relay used by the Workbench.
- `app.py` and `providers.py` — local service, provider adapters, local model discovery, and run history.
- `desktop.py` — Windows desktop shell and local service lifecycle.
- `tools/build_desktop.py` — Windows executable build.

Local run history is stored in SQLite under `~/.relay-workbench/runs.sqlite3`; set `RELAY_DATA_DIR` to choose another location. The desktop WebView profile and preferences are stored separately from the executable.
