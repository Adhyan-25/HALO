# Working on HALO

@AGENTS.md

HALO is a general-purpose AI assistant for coding help, writing, learning, and everyday questions. Workbench lets people choose a local or cloud model or use Smart routing. Files, cost controls, and developer tools are optional. Do not assume a general autonomous coding agent or an account-to-desktop key sync exists.

**Read first:** [current handoff, release evidence and next tasks](docs/IMPLEMENTATION_PROGRESS.md#current-handoff), then [README](README.md) for the feature you touch. Keep status in the implementation log instead of starting a separate task list. Release and deployment evidence changes over time; check GitHub Releases and the exact deployed commits before claiming something shipped.

## Run and test

Use Python 3.10+, Git and Node 22 (CI uses 22.23.2). From the repo root:

```sh
npm ci --ignore-scripts
npm run stage:pdf
python app.py --port 8765
```

Open `http://127.0.0.1:8765`. Start with a disposable data directory (set `RELAY_DATA_DIR` before launching) and a fresh browser profile when testing history or accounts. Mock providers and use synthetic files; Ollama is optional for ordinary development. For a Windows build or Pi-specific tests, see the linked handoff.

```sh
python -m unittest discover -s tests -p 'test_*.py'
node --test tests/*.test.cjs
python tests/browser_general_assistant_positioning.py
```

Install Python Playwright and its Chromium first for browser tests. Add the feature-specific checks listed in the handoff before opening a PR.

## Collaborating with your own GitHub and Claude

Follow the owner's requested delivery path. If the owner explicitly asks for a direct merge, fetch current upstream `main`, make the focused change, and commit/push directly to `main` without creating a pull request. Otherwise, use a permitted fork or feature branch and open a pull request against `Adhyan-25/HALO:main`. Release, deployment, and permission changes still require the applicable owner approval. Work from your checkout root so Claude Code can load this file; `/memory` lets you verify which project instructions are active.

Only committed files follow the branch. Personal Claude history/memory, GitHub permissions, provider credentials, databases and deployment access are not shared automatically. Do not put credentials, real prompts, local account data, or personal machine paths in files, screenshots, commits, or PRs.

**Next:** reproduce a real Windows edit on supported Ollama hardware and verify release/deployment parity. Keep local edit approval, Incognito, Strict Zero Cost, and guest access boundaries intact. See the handoff for the remaining checks and suggested order.
