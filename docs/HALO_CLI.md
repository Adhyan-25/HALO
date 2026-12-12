# HALO CLI

Give HALO a task with `halo run "task"`. Smart uses the Workbench router and discovers eligible installed Ollama models through the local HALO server. Add exact cloud model IDs with `--allow-cloud` when you approve using those models. Use `--candidate` to narrow the Smart pool, or `--model` to pin one exact model for the run. CLI settings are independent of browser storage. HALO does not save CLI runs to Workbench history.

In an interactive Smart run, type `/model` to list eligible models, `/model PROVIDER:MODEL` to pin upcoming stages, or `/model smart` to resume automatic selection. The switch takes effect at the next stage boundary. The active request finishes, and the run keeps its existing results and budget. Commands are available while the task is running in a terminal. Runs that read a piped excerpt use stdin for the excerpt.

## From source

Use Node 22 and a running local HALO server. Optionally run `npm link` in the checkout to use `halo run` in place of `node tools/halo-cli.cjs run`. For example, run `halo run "Draft a weekly study plan"`. For an optional project excerpt, on a supported POSIX machine approve the project when starting the server, then specify the exact relative path and inclusive line range in another terminal. The first approved root is `p1`, the second is `p2`. Restarting the server resets those grants. Check the root order before running the CLI.

```sh
python app.py --port 8765 --project-root /absolute/path/to/project
node tools/halo-cli.cjs run --model ollama:qwen3:4b --project p1 --excerpt README.md:1-5 "What is the project for?"
```

Choose a model installed on your machine. Use `--candidate` to limit Smart to named models. Every cloud recipient also requires its own `--allow-cloud`; that approves sending the question, selected excerpt text and derived results for this task. Configure the provider key in the local server process environment. The CLI does not read browser, hosted vault or desktop-saved keys.

```sh
node tools/halo-cli.cjs run --smart --candidate ollama:qwen3:4b --candidate gemini:gemini-2.5-flash --allow-cloud gemini:gemini-2.5-flash --budget 8000 --project p1 --excerpt README.md:1-5 --json "Summarize the purpose."
```

## On Windows

Start the matching HALO.exe. Download and extract `HALO-CLI-Windows-x64.zip` from the same release, then open PowerShell in the extracted directory. The ZIP includes Node. Run `.\halo.cmd run --port 18765 "Draft a weekly study plan"` for a prompt-only task. For a task with an excerpt, pipe the exact text and provide a relative source label and line range. Windows folder access remains unavailable. The source label and line numbers on stdin are supplied by the user.

```powershell
'The build target is Windows x64.' | .\halo.cmd run --port 18765 --model ollama:qwen3:4b --stdin build-notes.md:8-8 "What is the build target?"
```

Use `--help` for options. POSIX project reads use HALO's existing bounded, read-only Projects service. Model calls receive only the selected lines and opaque citation IDs. Each run accepts up to six project ranges of up to 80 lines, or one piped excerpt of up to 3,000 bytes. The assembled task must fit 4,000 bytes. A valid citation identifies a supplied excerpt. It does not establish that the answer correctly interprets it.

`--local-only` blocks cloud calls. `--strict-zero-cost` permits local routes and explicitly approved, server-verified free OpenRouter routes. `--budget` limits cloud tokens. `--cost-limit` rejects paid routes with unknown prices. This CLI does not import Workbench price overrides. Ctrl+C stops the client and prevents further steps. An already dispatched provider request can finish and incur usage. The client accepts only a local loopback port; use a trusted HALO process.

Human-readable output includes the answer, source ranges, models, route decisions and usage. JSON includes cited ranges and SHA-256 digests of the normalized excerpt text. Exit 0 means a completed answer, 1 means a routing or citation failure, and 2 means invalid input, source, or setup. The CLI exposes no model tools, shell execution, repository writes, or host-assistant integration.
