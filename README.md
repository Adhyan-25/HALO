# Relay

**Relay is a local workbench for finding out when a smaller model is enough.** It breaks a workflow into steps, picks a model for each step, checks the output, and escalates when a check fails. The first workflow turns source notes into a short, cited brief.

The question Relay is built to answer: **Can adaptive routing reduce cloud usage while still completing the same task?** The workbench lets you run identical inputs through three policies and see the result, cloud tokens, local inference time, and the reason for each routing decision.

## Try it in two minutes

Requires Python 3.10 or newer. No packages, model downloads, or API credentials are needed for Demo mode.

```sh
git clone https://github.com/Adhyan-25/relay-adaptive-runtime.git
cd relay-adaptive-runtime
python app.py
```

Open [Relay on localhost](http://127.0.0.1:8765/) if the browser does not open. On Windows, you can also double-click **Start Relay.cmd**. Use `--no-browser` to start the server without opening a tab, or `--port 8766` if port 8765 is already in use.

The home page has a retro routing console. Choose **Adaptive** or **Local only** and press **Dispatch** to see how each policy handles a missing citation in a simulated run. Open the **Workbench** tab to run tasks, view history, and compare policies. The workbench is also available directly at `/workbench`. Motion follows your device's reduced-motion preference.

1. Leave **Demo** selected and click **Load example**.
2. Click **Run task**. Expand the step details to see the model, input, routing reason, and validation result.
3. Click **Compare policies**. The benchmark runs the same goal, notes, and per-policy budget through adaptive, local-only, and cloud-only routing.
4. Open **History** to revisit saved runs and their traces.

## How the workflow works

| Step | What Relay does |
| --- | --- |
| Prepare | Splits and ranks source notes against the goal. At most five candidate excerpts enter the first model prompt. |
| Extract | Selects up to three cited excerpts. Relay checks that required source IDs appear and their quotes match the original text exactly. |
| Compose | Passes only the selected excerpts to the next stage. A single excerpt can be formatted directly without a second model call. |
| Validate and retry | Rejects malformed JSON, unknown or duplicate source IDs, altered quotes, and missing required evidence. An adaptive retry includes the failed check and relevant excerpts. |
| Record | Saves prompts, routing reasons, validation outcomes, token usage where reported, and elapsed time in a local SQLite database. |

Adaptive starts with the local model by default and allows at most one attempt on each tier per stage. Recent results for the same stage and input complexity can make Relay try cloud first when local has repeatedly failed. Local-only and cloud-only provide comparison baselines. The current router uses explicit rules and recorded outcomes.

### What the demo showed

One verified run used three incident notes. The simulated local composer deliberately dropped one citation so the retry path could be observed.

| Policy | Outcome | Estimated cloud tokens |
| --- | --- | ---: |
| Adaptive | Completed after one rejected local attempt and a cloud retry | 187 |
| Local only | Failed the required citation check | 0 |
| Strong only | Completed using the simulated cloud model | 341 |

The counts describe this simulated fixture. Live benchmarks are still needed to tell whether the routing policy saves money or time across real tasks. Compare completion alongside token usage because a failed run and a completed brief deliver different outcomes.

## Use live models

| Provider | Setup |
| --- | --- |
| Ollama | Start Ollama with at least one installed model. Relay discovers a model at startup. Set `OLLAMA_MODEL` to pick a specific installed model, then restart Relay. |
| OpenAI API | Set `OPENAI_API_KEY` and `OPENAI_MODEL` in the environment that starts Relay. Choose a model that supports Chat Completions with JSON output. The Codex desktop model setting is separate. |

Select **Live → Local only** to keep inference on your machine. Adaptive and cloud-only runs can send the goal and selected evidence to the configured cloud API. Live comparisons execute three workflows and may incur charges. To estimate those charges, set `RELAY_INPUT_USD_PER_MILLION` and `RELAY_OUTPUT_USD_PER_MILLION` to the model's flat input and output prices. Unknown usage stays unknown. The token budget is a conservative application estimate and actual provider billing can differ.

If Ollama cannot initialize its GPU, start Relay with `python app.py --cpu`. This requests CPU inference with a 4096-token context and allows up to seven minutes per local request. On the original development machine, Ollama detected `deepseek-r1:7b`, but GPU initialization failed and the initial CPU attempts timed out. A verified live brief on that setup and a credentialed cloud run are still pending.

## What's implemented

- A standalone, single-user browser workbench served by Python on the loopback interface.
- A cited brief workflow, compact model handoffs, deterministic validation, bounded retries, and outcome-informed routing.
- Demo, Ollama, and OpenAI API adapters. Live provider errors appear in the trace and HTTP 429 responses apply a cooldown.
- Per-run token allowances, optional estimated cloud spend, and a side-by-side policy comparison.
- SQLite run history. Desktop and narrow mobile layouts were checked in Edge, including the demo, benchmark, and saved trace.

The current workflow produces an extractive brief from input notes. Its checks establish source and quote fidelity. They cannot establish that the notes themselves are true or measure whether the brief contains the best evidence for the goal.

## What's next

| Priority | Work | What done looks like |
| --- | --- | --- |
| 1 | Validate live providers | Complete the same fixture on a practical local model and a configured cloud model, and confirm provider usage matches the trace. |
| 2 | Add automated regression coverage and a repeatable benchmark | Cover validation, escalation, and budget edges. Compare repeated live runs on a fixed task set and report completion, latency, cloud usage, and local resource cost together. |
| 3 | Improve routing and context selection | Keep history per model and task type. Measure how much context can be removed while preserving source fidelity, and account for speed, cost, and observed success when choosing a model. |
| 4 | Expand workflows and scheduling | Introduce a second well-scoped workflow, explicit dependencies, and provider quota tracking once the first workflow has reliable live benchmarks. |

## Project map and local data

| File | Responsibility |
| --- | --- |
| [app.py](app.py) | Local HTTP server, run and comparison endpoints, SQLite history, and cost estimates. |
| [runtime.py](runtime.py) | Workflow stages, prompt assembly, evidence checks, routing, and token budget. |
| [providers.py](providers.py) | Demo responses, Ollama discovery and inference, and OpenAI API calls. |
| [web/](web/) | Workbench, run history, provider status, and benchmark views. |

Run records, prompts, and selected excerpts are stored in `~/.relay-workbench/runs.sqlite3`. Set `RELAY_DATA_DIR` to put the database elsewhere. API keys stay in the server environment.
