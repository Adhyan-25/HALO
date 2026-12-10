"use strict";

(() => {
  const content = document.querySelector("#account-content");
  const heading = document.querySelector("#account-heading");
  const status = document.querySelector("#account-status");
  let email = "";
  let pending = false;
  // Do not keep an unsubmitted password if the browser restores this document.
  window.addEventListener("pagehide", () => {
    content.querySelectorAll("input[type=password]").forEach(input => { input.value = ""; });
  });

  function element(tag, text) {
    const item = document.createElement(tag);
    if (text !== undefined) item.textContent = text;
    return item;
  }

  function view(title, message = "", focus = true) {
    heading.textContent = title;
    status.textContent = message;
    content.replaceChildren();
    if (focus) heading.focus();
  }

  function button(label, handler) {
    const control = element("button", label);
    control.type = "button";
    control.className = "text-button";
    control.addEventListener("click", () => { if (!pending) handler(); });
    return control;
  }

  function links(...controls) {
    const group = element("div");
    group.className = "account-actions";
    group.append(...controls);
    content.append(group);
  }

  async function vaultRequest(payload, signal) {
    const response = await fetch("/api/vault", {
      method: payload ? "POST" : "GET",
      ...(payload ? { headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) } : {}),
      credentials: "same-origin",
      redirect: "error",
      signal,
      cache: "no-store",
    });
    const result = await response.json();
    if (!response.ok) throw Object.assign(new Error(result.error || "Could not access saved connections."), { status: response.status });
    return result;
  }

  const copyProviders = { anthropic: "Anthropic", gemini: "Gemini", groq: "Groq", openai: "OpenAI", openrouter: "OpenRouter" };

  function canWriteKey() {
    return window.isSecureContext && typeof window.ClipboardItem === "function" && typeof navigator.clipboard?.write === "function";
  }

  function copySavedKey(account, connections, provider) {
    view("Copy " + copyProviders[provider] + " key",
      "Confirm your HALO password to copy this one key. Paste it only somewhere you trust; your clipboard may keep a history.");
    authForm("Confirm password and copy", [passwordField(false)], async ({ password }) => {
      // Reserve clipboard access while the submit action is still a user gesture.
      // The raw key never goes into the page markup, local storage, or a fallback text field.
      let complete;
      const data = new Promise(resolve => { complete = resolve; });
      // Some browsers reject write() before they consume the item's promise.
      void data.catch(() => {});
      let write;
      try {
        write = navigator.clipboard.write([new ClipboardItem({ "text/plain": data })]);
      } catch {
        throw Object.assign(new Error("Clipboard access is unavailable in this browser."), { status: 400 });
      }
      const controller = new AbortController();
      const abort = () => controller.abort();
      window.addEventListener("pagehide", abort, { once: true });
      try {
        const transfer = vaultRequest({ action: "copy", provider, password }, controller.signal).then(result => {
          if (controller.signal.aborted) throw controller.signal.reason;
          if (typeof result.api_key !== "string" || !result.api_key) throw new Error("Missing clipboard data");
          return new Blob([result.api_key], { type: "text/plain" });
        });
        complete(transfer);
        const clipboardWrite = write.catch(error => {
          abort(); // Do not keep downloading key material if clipboard access was denied.
          throw error;
        });
        // Observe Auth failure directly instead of hiding it behind the clipboard rejection.
        const [received, clipboard] = await Promise.allSettled([transfer, clipboardWrite]);
        if (received.status === "rejected" && received.reason?.name !== "AbortError") throw received.reason;
        if (clipboard.status === "rejected" || received.status === "rejected") throw Object.assign(
          new Error("Clipboard access was blocked. The key was not copied."), { status: 400 });
      } finally {
        window.removeEventListener("pagehide", abort);
      }
      showSavedKeys(account, connections, "Key copied to your clipboard.");
    });
    links(button("Back to saved connections", () => showSavedKeys(account, connections)));
  }

  function showSavedKeys(account, connections, message = "") {
    view("Saved connections", message);
    const saved = Array.isArray(connections) ? connections.filter(row => row && Object.hasOwn(copyProviders, row.provider)) : [];
    if (!saved.length) content.append(element("p", "There are no provider keys saved to this account."));
    else {
      const list = element("ul");
      for (const connection of saved) {
        const row = element("li");
        row.append(button("Copy " + copyProviders[connection.provider] + " key",
          () => copySavedKey(account, saved, connection.provider)));
        list.append(row);
      }
      content.append(list);
    }
    links(button("Back to account settings", () => profile(account)));
  }

  async function request(action, values = {}) {
    const response = await fetch("/api/account", action ? {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, ...values }),
      cache: "no-store",
    } : { cache: "no-store" });
    const result = await response.json();
    if (!response.ok) {
      throw Object.assign(new Error(result.error ?? "Could not complete that request."), { status: response.status });
    }
    return result;
  }

  async function perform(work, onError) {
    if (pending) return;
    pending = true;
    content.setAttribute("aria-busy", "true");
    const buttons = [...content.querySelectorAll("button")].filter(item => !item.disabled);
    buttons.forEach(item => { item.disabled = true; });
    status.textContent = "Working…";
    try {
      await work();
    } catch (error) {
      if (onError?.(error)) return;
      status.textContent = error.status ? error.message : "Could not reach HALO accounts. Try again or continue as a guest.";
    } finally {
      pending = false;
      content.removeAttribute("aria-busy");
      buttons.forEach(item => { item.disabled = false; });
    }
  }

  const emailField = () => ["email", "Email address", { type: "email", autocomplete: "email", maxLength: 254, value: email }];
  const passwordField = fresh => ["password", fresh ? "New password" : "Password", {
    type: "password", autocomplete: fresh ? "new-password" : "current-password", minLength: fresh ? 12 : 1, maxLength: 72,
  }];
  const codeField = ["code", "Email code", { inputMode: "numeric", autocomplete: "one-time-code", pattern: "[0-9]{6,10}", maxLength: 10 }];

  function authForm(label, fields, submit, { root = content, protectedAction = false } = {}) {
    const form = element("form");
    form.method = "post";
    form.action = "/api/account";
    for (const [name, caption, options] of fields) {
      const fieldLabel = element("label", caption);
      const input = Object.assign(element("input"), { name, required: true }, options);
      fieldLabel.append(input);
      form.append(fieldLabel);
    }
    const control = element("button", label);
    control.type = "submit";
    control.className = "button button-primary";
    form.append(control);
    form.addEventListener("submit", event => {
      event.preventDefault();
      if (pending) return;
      const values = Object.fromEntries(new FormData(form));
      if (values.email) email = values.email;
      form.querySelectorAll("input[type=password]").forEach(input => { input.value = ""; });
      void perform(() => submit(values), error => {
        if (!protectedAction || error.status !== 401) return false;
        signIn("Sign in again to continue.");
        return true;
      });
    });
    root.append(form);
  }

  function signIn(message, focus = true) {
    view("Sign in", message, focus);
    window.dispatchEvent(new Event("halo:account-change"));
    authForm("Sign in", [emailField(), passwordField(false)], async values => profile(await request("sign-in", values)));
    const create = button("Create an account", signUp);
    create.classList.add("account-create");
    links(create, button("Forgot password?", () => resetRequest()), button("Verify email", () => verifyEmail()));
  }

  function signUp() {
    view("Create a HALO account", "Use at least 12 characters for your password.");
    authForm("Send verification code", [emailField(), passwordField(true)], async values => {
      const result = await request("sign-up", values);
      verifyEmail(result.message);
    });
    links(button("Back to sign in", () => signIn()));
  }

  function verifyEmail(message = "Enter the code sent to your email address.") {
    view("Verify your email", message);
    authForm("Verify email", [emailField(), codeField], async values => {
      const result = await request("verify", values);
      signIn(result.message);
    });
    links(button("Resend code", () => {
      const field = content.querySelector("input[name=email]");
      if (!field.reportValidity()) return;
      email = field.value;
      void perform(async () => { status.textContent = (await request("resend", { email })).message; });
    }), button("Back to sign in", () => signIn()));
  }

  function resetRequest() {
    view("Reset your password");
    authForm("Send reset code", [emailField()], async values => {
      const result = await request("request-reset", values);
      resetPassword(result.message);
    });
    links(button("I already have a reset code", () => resetPassword()), button("Back to sign in", () => signIn()));
  }

  function resetPassword(message = "Enter your email code and a new password of at least 12 characters.") {
    view("Choose a new password", message);
    authForm("Change password", [emailField(), codeField, passwordField(true)], async values => {
      const result = await request("reset", values);
      signIn(result.message);
    });
    links(button("Request a new code", resetRequest), button("Back to sign in", () => signIn()));
  }

  function profile(result, message = "", focus = true) {
    email = result.account.email;
    view("Account settings", message, focus);
    window.dispatchEvent(new Event("halo:account-change"));
    const identity = element("p", email);
    identity.className = "account-identity";
    content.append(identity);
    if (result.provider_key_sync) {
      const vault = element("p", "To keep a provider key after you sign out, choose Save to HALO account when connecting it in Workbench.");
      vault.className = "account-vault-note";
      content.append(vault);
      if (result.provider_key_copy && canWriteKey()) {
        links(button("Copy a saved key", () => void perform(async () => {
          const saved = await vaultRequest();
          showSavedKeys(result, saved.connections);
        }, error => {
          if (error.status !== 401) return false;
          signIn("Sign in again to continue.");
          return true;
        })));
      }
    }
    authForm("Save profile", [["display_name", "Display name", {
      value: result.account.display_name, required: false, maxLength: 80, autocomplete: "nickname",
    }]], async values => profile(await request("save-profile", values), "Profile saved."), { protectedAction: true });
    links(button("Change password by email", resetRequest), button("Sign out", () => void perform(async () => {
      const result = await request("logout");
      email = "";
      signIn(result.message);
    })));
    if (!result.can_delete) {
      content.append(element("p", "Account deletion is unavailable on this deployment."));
      return;
    }
    const deletion = element("details");
    deletion.append(element("summary", "Delete account"),
      element("p", "This permanently deletes your HALO account and cloud profile. Local Workbench data stays on this device."));
    authForm("Permanently delete account", [
      passwordField(false), ["confirmation", "Type DELETE to confirm", { pattern: "DELETE", autocomplete: "off" }],
    ], async values => {
      const result = await request("delete", values);
      email = "";
      signIn(result.message);
    }, { root: deletion });
    content.append(deletion);
  }

  async function load() {
    const availability = await request();
    if (availability.state === "external") {
      view("Sign in to HALO", "Sign in or create an account in your system browser. The desktop app does not receive your password or browser session.", false);
      links(button("Open sign-in in browser", () => void perform(async () => {
        status.textContent = (await request("open")).message;
      })));
    } else if (availability.state === "available") {
      const result = await request("session");
      if (result.state === "signed-in") profile(result, "", false);
      else signIn("Use your verified email to sign in.", false);
    } else {
      view("Accounts unavailable", "HALO account access is not configured here. You can continue as a guest.", false);
    }
  }

  function start() {
    void perform(load, error => {
      view("Accounts unavailable", error.status ? error.message : "Could not reach HALO accounts. You can continue as a guest.", false);
      links(button("Try again", start));
      return true;
    });
  }

  start();
})();
