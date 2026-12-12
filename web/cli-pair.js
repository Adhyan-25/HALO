"use strict";

(() => {
  const panel = document.querySelector("#pair-panel");
  const form = document.querySelector("#pair-form");
  const input = document.querySelector("#pair-code");
  const status = document.querySelector("#pair-status");
  const confirmation = document.querySelector("#pair-confirm");
  const controls = [...panel.querySelectorAll("input, button")];
  let reviewed;
  let busy = false;

  async function post(payload) {
    const response = await fetch("/api/cli-pair", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
      credentials: "same-origin",
      redirect: "error",
      signal: AbortSignal.timeout(15000),
    });
    if (!response.ok) {
      const message = ({
        401: "Sign in to HALO Account, then try again.",
        403: "This account cannot approve the request. Check your account and saved connection.",
        404: "This code is invalid or has expired. Check your terminal or start again.",
        409: "This request has changed. Start again in your terminal.",
        410: "This code has expired. Start again in your terminal.",
        429: "Too many requests. Wait a moment and try again.",
        503: "HALO account connections are unavailable right now. Try again later.",
      })[response.status] || "Could not complete the request. Check the code and try again.";
      throw new Error(message);
    }
    const result = await response.json();
    if (result?.status === "slow_down") throw new Error("Too many requests. Wait a moment and try again.");
    if (result?.status === "unavailable") {
      throw new Error("Check the code and make sure your signed-in account has a saved connection for the model’s provider.");
    }
    return result;
  }

  async function perform(work) {
    if (busy) return;
    busy = true;
    controls.forEach(control => { control.disabled = true; });
    panel.setAttribute("aria-busy", "true");
    status.textContent = "Working…";
    try {
      await work();
    } catch (error) {
      status.textContent = error instanceof TypeError || error.name === "TimeoutError" || error instanceof SyntaxError
        ? "Could not reach HALO. Try again."
        : error.message;
    } finally {
      busy = false;
      controls.forEach(control => { control.disabled = false; });
      panel.removeAttribute("aria-busy");
    }
  }

  function resetReview() {
    reviewed = undefined;
    document.querySelector("#pair-reviewed-code").textContent = "";
    document.querySelector("#pair-model").textContent = "";
    confirmation.hidden = true;
    input.value = "";
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    const user_code = input.value.replace(/[\s-]/g, "").toLowerCase();
    if (!/^[a-f0-9]{10}$/.test(user_code)) {
      status.textContent = "Enter the 10-character code from your terminal.";
      input.focus();
      return;
    }
    void perform(async () => {
      const { status: requestStatus, provider, model } = await post({ action: "inspect", user_code });
      if (requestStatus !== "pending" || !/^[a-z]+$/.test(provider || "") ||
          !/^[a-zA-Z0-9._:/-]{1,120}$/.test(model || "")) {
        throw new Error("This request could not be reviewed. Start again in your terminal.");
      }
      reviewed = { user_code, provider, model };
      document.querySelector("#pair-reviewed-code").textContent = user_code;
      document.querySelector("#pair-model").textContent = provider + ":" + model;
      form.hidden = true;
      confirmation.hidden = false;
      status.textContent = "";
      document.querySelector("#pair-confirm-heading").focus();
    });
  });

  for (const action of ["approve", "deny"]) {
    document.querySelector("#pair-" + action).addEventListener("click", () => {
      if (!reviewed) return;
      void perform(async () => {
        const { status: requestStatus } = await post({ action, ...reviewed });
        if (requestStatus !== (action === "approve" ? "approved" : "denied")) {
          throw new Error("HALO could not confirm your choice. Check your terminal.");
        }
        resetReview();
        status.textContent = action === "approve"
          ? "Approved. Return to your terminal."
          : "Denied. You can close this tab.";
        status.focus();
      });
    });
  }

  document.querySelector("#pair-change").addEventListener("click", () => {
    resetReview();
    form.hidden = false;
    status.textContent = "";
    input.focus();
  });
  form.hidden = false;
})();
