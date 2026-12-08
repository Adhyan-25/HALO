(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.HaloProviderKeyStore = api;
})(typeof globalThis === "undefined" ? this : globalThis, function () {
  const PREFIX = "relay.provider.key.";
  const PROVIDERS = new Set(["anthropic", "gemini", "groq", "openai", "openrouter"]);

  function createProviderKeyStore({ localStorage, sessionStorage } = {}) {
    const keys = new Map();
    const legacy = new Set();
    for (const provider of PROVIDERS) {
      const storageKey = PREFIX + provider;
      let oldLocal = "";
      let oldSession = "";
      try { oldLocal = localStorage?.getItem(storageKey) || ""; } catch { /* storage can be disabled */ }
      try { oldSession = sessionStorage?.getItem(storageKey) || ""; } catch { /* storage can be disabled */ }
      if (oldLocal || oldSession) {
        keys.set(provider, oldSession || oldLocal);
        legacy.add(provider);
      }
      try { localStorage?.removeItem(storageKey); } catch { /* keep the current tab usable */ }
      try { sessionStorage?.removeItem(storageKey); } catch { /* keep the current tab usable */ }
    }

    return Object.freeze({
      get(provider) { return PROVIDERS.has(provider) ? keys.get(provider) || "" : ""; },
      set(provider, value) {
        if (!PROVIDERS.has(provider) || typeof value !== "string") return false;
        if (value) keys.set(provider, value);
        else keys.delete(provider);
        legacy.delete(provider);
        return true;
      },
      remove(provider) {
        if (!PROVIDERS.has(provider)) return false;
        keys.delete(provider);
        legacy.delete(provider);
        return true;
      },
      legacyProviders() { return [...legacy].sort(); },
    });
  }

  return { createProviderKeyStore };
});
