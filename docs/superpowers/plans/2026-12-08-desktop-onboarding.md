# Desktop onboarding and compact Workbench

Goal: make the Windows download easy to find and set up, while showing routing and cloud usage only when needed.

Use the existing vanilla HTML/CSS/JS and bundled Python desktop app. Preserve the paper/rust design. The user has delegated routine design and implementation choices; no additional approval step is needed.

- [x] Add a prominent Windows download section explaining implemented desktop functions, requirements, and the complete setup guide. Add GitHub star links on the home page and Workbench (shared by desktop).
- [x] Create `/guide` with graphical and command-line paths for running Demo, connecting cloud keys, installing WebView2/Ollama, troubleshooting, and updates. Ship the guide and styles inside the executable and expose a persistent offline copy if startup fails.
- [x] Add a cloud-only usage disclosure using the effective models for the chosen routing policy. Label it as task-budget usage; handle unknown usage and over-budget results truthfully. Keep token-budget controls available for configuration.
- [x] Verify disclosures, task validation, browser Demo execution, cloud model and policy switching, guide navigation, narrow layouts, and the packaged native window. Verify packaged Demo execution and bundled help through its local API. Build desktop-v0.1.1 and update README.

Delivery target: publish desktop-v0.1.1 with checksum and notices, push source, and confirm production deployment. GitHub Releases records the published artifact and commit.

Risks to check: hidden required textarea must expand before focus; local Ollama must not trigger cloud UI by itself; old runs and model changes must not present stale percentages; unknown provider usage must never become 0%; offline help must not depend on localhost or script execution.
