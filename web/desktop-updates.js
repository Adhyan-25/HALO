(function (root) {
  "use strict";
  let updating = false;

  function describe(status) {
    const state = status.state;
    const pending = ["checking", "downloading", "installing"].includes(state);
    const preparing = state === "downloading" && status.progress === 100;
    const titles = {
      idle: "Ready to check for updates",
      checking: "Checking for updates…",
      up_to_date: "Up to date",
      available: `Update available — v${status.latest_version}`,
      downloading: preparing ? "Preparing to restart..." : `Downloading update… ${status.progress || 0}%`,
      installing: "Restarting HALO to finish the update…",
      error: "Couldn't check for updates"
    };
    return {
      title: titles[state] || titles.idle,
      detail: status.install_warning || status.error || (state === "up_to_date" ? "You're using the latest version of HALO."
        : state === "available" ? "Install the latest version when you're ready. HALO will restart."
        : preparing ? "Download verified. HALO will close and reopen automatically."
        : state === "downloading" ? "Downloading and verifying the new version. Keep HALO open."
        : "HALO checks when it opens. You choose when to install."),
      install: Boolean(status.supported && ["available", "downloading", "installing"].includes(state)),
      installLabel: preparing ? "Preparing..." : state === "downloading" ? "Downloading…" : state === "installing" ? "Restarting…" : "Update & restart",
      installDisabled: pending,
      checkDisabled: pending
    };
  }

  function makeDialog() {
    const dialog = document.createElement("dialog");
    dialog.id = "desktop-updates-dialog";
    dialog.setAttribute("aria-labelledby", "updates-title");
    // Fixed application copy only. All server-provided values use textContent.
    dialog.innerHTML = `
      <header class="update-dialog-head">
        <h2 id="updates-title">App updates</h2>
        <form method="dialog"><button class="update-dialog-close" aria-label="Close updates" autofocus>×</button></form>
      </header>
      <section class="desktop-updates" aria-label="Installed version and update status">
        <div class="updates-summary">
          <p id="update-status" class="update-status" role="status" aria-live="polite">Checking for updates…</p>
          <span id="installed-version" class="update-version"></span>
        </div>
        <p id="update-detail" class="update-note">HALO checks when it opens. You choose when to install.</p>
        <div class="update-dialog-actions">
          <button id="update-check" type="button" disabled>Check for updates</button>
          <button id="update-install" type="button" hidden>Update &amp; restart</button>
        </div>
        <p class="update-note">History, preferences, and remembered connections are kept. Session-only API keys need to be entered again after restart.</p>
      </section>`;
    document.body.append(dialog);
    return dialog;
  }

  function start(isBusy) {
    const nav = document.querySelector("#updates-open");
    if (!nav || nav.dataset.started) return;
    nav.dataset.started = "true";
    const dialog = makeDialog();
    const section = dialog.querySelector(".desktop-updates");
    const check = dialog.querySelector("#update-check");
    const install = dialog.querySelector("#update-install");
    const detail = dialog.querySelector("#update-detail");
    const statusText = dialog.querySelector("#update-status");
    const installedVersion = dialog.querySelector("#installed-version");
    let timer;
    let requesting = false;
    nav.hidden = false;
    function openUpdates() {
      if (!dialog.open) dialog.showModal();
    }
    nav.addEventListener("click", openUpdates);
    dialog.addEventListener("close", () => nav.focus({ preventScroll: true }));
    if (!nav.hasAttribute("data-public-desktop-updates")) {
      // Keep old Desktop Workbench deep links working. Guide #updates remains an anchor.
      const followUpdateLink = () => { if (root.location?.hash === "#updates") openUpdates(); };
      root.addEventListener?.("hashchange", followUpdateLink);
      followUpdateLink();
    }

    function lockWorkflows(active) {
      if (updating === active) return;
      updating = active;
      for (const button of document.querySelectorAll("#run-button, #compare-button, #benchmark-button")) button.disabled = active;
    }

    function render(status) {
      const view = describe(status);
      lockWorkflows(["downloading", "installing"].includes(status.state));
      section.dataset.state = status.state;
      nav.dataset.state = status.state;
      installedVersion.textContent = status.current_version ? `v${status.current_version}` : "";
      statusText.textContent = view.title;
      detail.textContent = view.detail;
      check.disabled = view.checkDisabled;
      install.hidden = !view.install;
      install.disabled = view.installDisabled;
      install.textContent = view.installLabel;
      clearTimeout(timer);
      if (["checking", "downloading", "installing"].includes(status.state)) timer = setTimeout(() => request(), 800);
    }

    async function request(action) {
      if (requesting) return;
      requesting = true;
      if (action === "install") lockWorkflows(true);
      if (action) { check.disabled = true; install.disabled = true; }
      try {
        const response = await fetch(`/api/updates${action ? "/" + action : ""}`, action ? {
          method: "POST", headers: { "Content-Type": "application/json" }, body: "{}"
        } : {});
        const status = await response.json();
        if (!response.ok) {
          if (action === "install" && response.status === 409) {
            // The desktop server refused the install while another page was running a task.
            lockWorkflows(false);
            check.disabled = false;
            install.disabled = false;
            detail.textContent = status.error || "Wait for the current task to finish before updating.";
            return;
          }
          throw new Error(status.error || "Couldn't check for updates.");
        }
        render(status);
      } catch (error) {
        detail.textContent = error.message + " You can keep using HALO and try again.";
        statusText.textContent = "Update check unavailable";
        check.disabled = false;
        install.hidden = true;
        clearTimeout(timer);
        if (updating) {
          detail.textContent = "Waiting for the update status. New tasks stay paused until HALO reconnects.";
          timer = setTimeout(() => request(), 1500);
        }
      } finally {
        requesting = false;
      }
    }

    check.addEventListener("click", () => request("check"));
    install.addEventListener("click", () => {
      if (isBusy()) { detail.textContent = "Wait for your current task to finish before updating."; return; }
      request("install");
    });
    request();
  }

  const api = { describe, start, isInstalling: () => updating };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else {
    root.HaloUpdates = api;
    // Only the native local server adds this marker, never the hosted pages.
    if (document.querySelector("[data-public-desktop-updates]")) start(() => false);
  }
})(typeof globalThis === "undefined" ? this : globalThis);
