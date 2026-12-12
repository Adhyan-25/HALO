# HALO CLI

Install with Node.js 22 or later, then open the quick start:

```powershell
npm install -g halo-workbench; if ($LASTEXITCODE -eq 0) { halo help }
```

Run `halo` or `halo help` to see the quick start and detected local models. Use `halo models` to list the models again or `halo run --help` for all options. With Ollama running and at least one local model installed, run:

```sh
halo run "Draft a weekly study plan"
```

For cloud models and approved project roots, use a local HALO server. If you use [HALO Desktop](https://github.com/Adhyan-25/HALO/releases) as your relay, use port 18765:

```sh
halo run --port 18765 "Draft a weekly study plan"
```

Choose Smart routing or an installed model at the prompt. Use `--smart` to select automatic routing or `--model ollama:qwen3:4b` to pin that model if installed. During an interactive Smart run, enter `/model` to list eligible models or `/model PROVIDER:MODEL` to switch at the next stage. Run `halo help` for commands and options.

See the [HALO CLI guide](https://github.com/Adhyan-25/HALO/blob/main/docs/HALO_CLI.md) for cloud opt-in and other options.
