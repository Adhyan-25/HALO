(() => {
  const root = document.documentElement;
  const storageKey = "halo-theme";
  const themeColor = document.querySelector('meta[name="theme-color"]');
  const lightThemeColor = themeColor?.content || "#eee5d1";

  function apply(theme, persist = false) {
    const selected = theme === "dark" ? "dark" : "light";
    root.dataset.theme = selected;
    if (persist) {
      try { localStorage.setItem(storageKey, selected); } catch { /* Theme still applies for this page. */ }
    }
    if (themeColor) themeColor.content = selected === "dark" ? "#1b1a16" : lightThemeColor;
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      const next = selected === "dark" ? "light" : "dark";
      const label = `Switch to ${next} theme`;
      button.setAttribute("aria-pressed", String(selected === "dark"));
      button.setAttribute("aria-label", label);
      button.title = label;
      const icon = button.querySelector(".theme-toggle-icon");
      if (icon) icon.textContent = selected === "dark" ? "☼" : "☾";
    });
  }

  apply(root.dataset.theme);
  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      apply(root.dataset.theme === "dark" ? "light" : "dark", true);
    });
  });
})();
