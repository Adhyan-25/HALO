# HALO

**A local-first AI workbench that routes each task to a suitable model, in the browser, on Windows or in the terminal.**

[Open HALO](https://halo-adhyan-25.vercel.app) · [Download for Windows](https://github.com/Adhyan-25/HALO/releases/latest/download/HALO-Setup.exe) · [User guide](docs/USER_GUIDE.md) · [CLI](docs/HALO_CLI.md)

![HALO answering from an attached note in Source mode, quoting the file and line without calling a model](docs/media/demo.gif)

## Overview

Use one model for a direct answer, let Smart routing split and check a task, or run a team of local models on a Windows project. Local models keep the work on your computer; cloud models use your own keys.

## Features

- **Smart routing**: picks eligible models per step, checks output and retries, and shows what ran.
- **Local inference**: Ollama, or GGUF files in RAM, on a compatible GPU, or memory-mapped from SSD.
- **Project agents**: parallel local reviewers, with each edit or command approved by you.
- **Source mode**: quotes matching lines from notes and PDFs with references, without a model.
- **Cost and privacy controls**: estimates before sending, spend limits, Strict Zero Cost and Incognito.
- **Halodive**: dictation and reviewed Windows actions inside the desktop app.

## Architecture

```mermaid
flowchart TB
  subgraph Clients
    WEB["Web workbench<br/>web/"]
    DESK["Windows app<br/>desktop.py + WebView2"]
    CLI["CLI<br/>tools/halo-cli.cjs"]
  end
  subgraph Hosted["Vercel"]
    RELAY["api/relay"]
    ACC["api/account, vault,<br/>github, admin"]
  end
  subgraph Local["This computer"]
    SRV["app.py<br/>local server"]
    ENG["ram_engine.py / ssd_engine.py<br/>Magnitude, llama.cpp"]
    OLL["Ollama"]
    TOOLS["project_tools.py<br/>approved actions"]
    SQL[("SQLite history")]
  end
  WEB --> RELAY
  WEB --> ACC
  ACC --> SB[("Supabase")]
  DESK --> SRV
  SRV --> ENG
  SRV --> OLL
  SRV --> TOOLS
  SRV --> SQL
  RELAY --> CLOUD["Cloud model providers"]
  CLI --> OLL
  CLI --> CLOUD
  CLI -. hosted mode .-> RELAY
  SRV --> CLOUD
```

The hosted site and the desktop app share the same front end. The desktop serves it from a local Python server, which is what gives it access to local models, project folders and Windows Credential Manager.

## Tech stack

JavaScript · Python · Node.js serverless functions · Supabase · SQLite · llama.cpp · Magnitude · Ollama · Vercel

## Getting started

**Use it:** open [Workbench](https://halo-adhyan-25.vercel.app/workbench) and connect a provider, or run [HALO-Setup.exe](https://github.com/Adhyan-25/HALO/releases/latest/download/HALO-Setup.exe) on Windows 10 22H2 or 11 (x64) for local models. The installer is unsigned. See the [Windows quick start](docs/USER_GUIDE.md#windows-quick-start).

**Terminal:**

```bash
npm install -g halo-workbench
halo run "Draft a weekly study plan"
```

**From source** (Python 3.10+, Node 22):

```bash
git clone https://github.com/Adhyan-25/HALO.git
cd HALO
npm ci --ignore-scripts
npm run stage:pdf
python app.py                 # http://127.0.0.1:8765
```

Hosted accounts need extra setup: [Account setup](docs/ACCOUNT_SETUP.md).

## Project structure

```
web/        front end (workbench, guide, account)
api/        Vercel functions
app.py      local server; desktop.py is the Windows entry point
*_engine.py local inference
tools/      CLI, installer and desktop build
tests/      browser and unit checks
docs/       guides and design notes
```

## Testing

Checks use synthetic inputs and need no keys. They do not prove a live provider or a particular Windows build.

```bash
python tests/browser_public_release.py
python tests/browser_workbench_chat.py
```

The [full verification list](docs/USER_GUIDE.md#verification) and release steps are in the user guide.

## Roadmap

See the [feature roadmap](docs/HALO_FEATURE_ROADMAP.md).
