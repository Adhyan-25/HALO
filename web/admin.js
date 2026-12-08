(() => {
  const state = document.querySelector("#admin-state");
  const content = document.querySelector("#admin-content");
  const text = (tag, value) => { const node = document.createElement(tag); node.textContent = value; return node; };
  const showError = (message, link) => {
    state.replaceChildren(text("p", message));
    if (link) {
      const anchor = document.createElement("a");
      anchor.href = link.href;
      anchor.textContent = link.label;
      state.append(anchor);
    }
  };
  const formatTime = value => {
    const date = new Date(value);
    return Number.isFinite(date.getTime()) ? date.toLocaleString() : "Date unavailable";
  };
  async function load() {
    try {
      const response = await fetch("/api/admin", { cache: "no-store" });
      const data = await response.json().catch(() => null);
      if (response.status === 401) return showError("Sign in to your HALO account to continue.", { href: "/account", label: "Open account settings" });
      if (response.status === 403) return showError("This account does not have HALO admin access.");
      if (!response.ok || !data) return showError(data?.error || "Admin tools are unavailable on this deployment.");
      state.hidden = true;
      content.hidden = false;
      document.querySelector("#user-count").textContent = Number.isSafeInteger(data.user_count) ? data.user_count.toLocaleString() : "Unavailable";
      const providers = document.querySelector("#provider-health");
      providers.replaceChildren(...(data.providers || []).map(item => {
        const line = document.createElement("li");
        line.append(text("strong", item.provider + ": "), text("span", item.state === "configured" ? "server configured" : "not configured"));
        return line;
      }));
      document.querySelector("#metadata-status").textContent = [data.model_catalogue?.editable_here
        ? "Catalogue management is enabled." : "The existing public model catalogue has no HALO-owned records to edit.",
      data.subscriptions?.available ? "Subscription metadata is available." : "HALO does not store subscription records."].join(" ");
      const audit = document.querySelector("#audit-list");
      audit.replaceChildren(...(data.audit || []).map(record => {
        const line = document.createElement("li");
        line.append(text("strong", record.action.replaceAll("_", " ")));
        if (record.target_user_id) line.append(text("span", ` · target ${record.target_user_id}`));
        line.append(text("time", formatTime(record.created_at)));
        return line;
      }));
    } catch { showError("Could not reach HALO admin services."); }
  }
  document.querySelector("#run-demo-tests").addEventListener("click", async event => {
    const button = event.currentTarget;
    const list = document.querySelector("#demo-results");
    button.disabled = true;
      list.replaceChildren(text("li", "Loading isolated mock scenarios…"));
    try {
      const response = await fetch("/api/admin", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "demo-test" }) });
      const data = await response.json().catch(() => null);
      if (!response.ok || data?.mode !== "demo" || data.live_inference !== false || !Array.isArray(data.scenarios)) throw new Error();
      list.replaceChildren(...data.scenarios.map(scenario => text("li", `Mock scenario · ${scenario}`)));
    } catch { list.replaceChildren(text("li", "Mock scenarios are unavailable. No live request was sent.")); }
    finally { button.disabled = false; }
  });
  load();
})();
