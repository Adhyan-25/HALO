(() => {
  "use strict";
  const links = Array.from(document.querySelectorAll("[data-admin-nav]"));
  // The EXE delegates accounts to the system browser and has no hosted session.
  if (!links.length || ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)) return;
  let generation = 0;

  function hide() {
    generation++;
    for (const link of links) link.hidden = true;
  }

  async function verify() {
    hide();
    const current = generation;
    try {
      const response = await fetch("/api/admin?capability=nav", {
        credentials: "same-origin", cache: "no-store", redirect: "error", signal: AbortSignal.timeout(5000),
      });
      if (!response.ok) return;
      const { can_admin } = await response.json();
      if (can_admin === true && current === generation) {
        for (const link of links) link.hidden = false;
      }
    } catch { /* Unverified sessions never see the Admin link. */ }
  }

  window.addEventListener("halo:account-change", verify);
  window.addEventListener("pagehide", hide);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) hide();
    else void verify();
  });
  window.addEventListener("pageshow", event => { if (event.persisted) void verify(); });
  void verify();
})();
