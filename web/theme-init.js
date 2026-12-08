(() => {
  try {
    document.documentElement.dataset.theme = localStorage.getItem("halo-theme") === "dark" ? "dark" : "light";
  } catch {
    document.documentElement.dataset.theme = "light";
  }
})();
