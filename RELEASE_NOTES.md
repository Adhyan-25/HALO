# HALO Desktop 0.3.0

- HALO checks for the latest stable release in the background whenever it opens.
- The Workbench has a clear Updates button. Settings shows the installed version, **Up to date**, or the available version.
- **Check for updates** lets you check whenever you want. **Update & restart** downloads, verifies, replaces, and reopens HALO.
- Updates install only when requested. Failed checks/downloads leave the app usable; the previous executable is kept as a recovery backup in the app's update cache.
- History, preferences, local models, and remembered provider connections keep their existing locations. API keys saved for the current session need to be entered again after restart.
- Includes the transparent diagonal gold halo icon and recent focus/dropdown/motion fixes.

Windows 10/11 x64 portable preview. Microsoft WebView2 is required. The executable is unsigned. Ollama/model files and cloud-provider keys are configured separately.

Users of 0.2.x need to download 0.3.0 once to receive the updater. Future desktop updates are distributed as new versioned GitHub releases. Website deployments alone do not replace an installed desktop build.
