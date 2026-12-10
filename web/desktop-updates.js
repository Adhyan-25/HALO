(function (root) {
  "use strict";
  let updating = false;

  function describe(status) {
    const state = status.state;
    const pending = ["checking", "downloading", "installing"].includes(state);
    const titles = {
      idle: "Ready to check for updates",
      checking: "Checking for updates…",
      up_to_date: "Up to date",
      available: `Update available — v${status.latest_version}`,
      downloading: `Downloading update… ${status.progress || 0}%`,
      installing: "Restarting HALO to finish the update…",
      error: "Couldn't check for updates"
    };
    return {
      title: titles[state] || titles.idle,
      detail: status.install_warning || status.error || (state === "up_to_date" ? "You're using the latest version of HALO."
        : state === "available" ? "Install the latest version when you're ready. HALO will restart."
        : state === "downloading" ? "Downloading and verifying the new version. Keep HALO open."
        : "HALO checks when it opens. You choose when to install."),
      install: Boolean(status.supported && ["available", "downloading", "installing"].includes(state)),
      installLabel: state === "downloading" ? "Downloading…" : state === "installing" ? "Restarting…" : "Update & restart",
      installDisabled: pending,
      checkDisabled: pending
    };
  }

  function start(isBusy) {
    const section = document.querySelector("#desktop-updates");
    if (!section || section.dataset.started) return;
    section.dataset.started = "true";
    section.hidden = false;
    const nav = document.querySelector("#updates-open");
    const check = document.querySelector("#update-check");
    const install = document.querySelector("#update-install");
    const detail = document.querySelector("#update-detail");
    const settings = document.querySelector("#settings");
    let timer;
    let requesting = false;
    nav.hidden = false;
    function openUpdates() {
      if (!settings.open) settings.showModal();
      section.scrollIntoView({ block: "nearest" });
    }
    nav.addEventListener("click", openUpdates);
    function followUpdateLink() {
      if (root.location?.hash === "#updates") openUpdates();
    }
    root.addEventListener?.("hashchange", followUpdateLink);
    followUpdateLink();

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
      nav.textContent = status.state === "available" ? "Update available" : status.state === "up_to_date" ? "Up to date" : "Updates";
      document.querySelector("#installed-version").textContent = `v${status.current_version}`;
      document.querySelector("#update-status").textContent = view.title;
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
        if (!response.ok) throw new Error(status.error || "Couldn't check for updates.");
        render(status);
      } catch (error) {
        detail.textContent = error.message + " You can keep using HALO and try again.";
        document.querySelector("#update-status").textContent = "Update check unavailable";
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
  else root.HaloUpdates = api;
})(typeof globalThis === "undefined" ? this : globalThis);
