# HALO CLI

Give HALO a task with `halo run "task"`. Smart uses the Workbench router and discovers eligible installed Ollama models through the local HALO server. Add exact cloud model IDs with `--allow-cloud` when you approve using those models. Use `--candidate` to narrow the Smart pool, or `--model` to pin one exact model for the run. CLI settings are independent of browser storage. HALO does not save CLI runs to Workbench history.

In an interactive Smart run, type `/model` to list eligible models, `/model PROVIDER:MODEL` to pin upcoming stages, or `/model smart` to resume automatic selection. The switch takes effect at the next stage boundary. The active request finishes, and the run keeps its existing results and budget. Commands are available while the task is running in a terminal. Runs that read a piped excerpt use stdin for the excerpt.

## Run a task

Start the local HALO server. From a source checkout, use Node 22 and run either command below. After `npm link`, you can use `halo run` in place of `node tools/halo-cli.cjs run`.

```sh
node tools/halo-cli.cjs run "Draft a weekly study plan"
node tools/halo-cli.cjs run --model ollama:qwen3:4b "Draft a weekly study plan"
```

On Windows, start the matching HALO.exe and extract `HALO-CLI-Windows-x64.zip` from the same release. The ZIP includes Node. From the extracted directory in PowerShell, run the CLI against HALO Desktop on port 18765.

```powershell
.\halo.cmd run --port 18765 "Draft a weekly study plan"
```

Configure cloud provider keys in the local HALO server environment. Name every approved cloud model with `--allow-cloud PROVIDER:MODEL`. That approval covers the task, any excerpts you attach, and derived results that the run sends to that model.

## Optional project sources and citations

When a task uses source material, opt in by naming approved excerpt ranges on POSIX or piping an exact excerpt on any supported platform. Start the POSIX server with `python app.py --port 8765 --project-root /absolute/path/to/project`. Use the root ID assigned at startup. `p1` denotes the first approved root.

```sh
node tools/halo-cli.cjs run --project p1 --excerpt README.md:1-5 "What is the project for?"
```

```powershell
'The build target is Windows x64.' | .\halo.cmd run --port 18765 --stdin build-notes.md:8-8 "What is the build target?"
```

Source runs send only the selected lines and opaque citation IDs, then validate the answer's citations against those excerpts. Approve up to six project ranges of up to 80 lines, or one piped excerpt of up to 3,000 bytes. The assembled task must fit 4,000 bytes.

## Limits and output

`--local-only` blocks cloud calls. `--strict-zero-cost` permits local routes and explicitly approved, server-verified free OpenRouter routes. `--budget` limits cloud tokens. `--cost-limit` rejects paid routes with unknown prices. This CLI does not import Workbench price overrides. Ctrl+C stops the client and prevents further steps. An already dispatched provider request can finish and incur usage. The client accepts only a local loopback port; use a trusted HALO process.

Human-readable output includes the answer, source ranges, models, route decisions and usage. JSON includes cited ranges and SHA-256 digests of the normalized excerpt text. Exit 0 means a completed answer, 1 means a routing or citation failure, and 2 means invalid input, source, or setup. The CLI exposes no model tools, shell execution, repository writes, or host-assistant integration.
