(() => {
  "use strict";

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (reduceMotion.matches || !("IntersectionObserver" in window)) return;

  const selector = ".reveal, .halo-card, .minimal-title, .guide-download, .why-content-section > h2, .workbench .welcome";
  document.documentElement.classList.add("halo-motion-enabled");
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.target.hasAttribute("data-reveal-repeat")) {
        entry.target.classList.toggle("halo-scroll-visible", entry.isIntersecting);
        continue;
      }
      if (!entry.isIntersecting) continue;
      entry.target.classList.add("halo-scroll-visible");
      observer.unobserve(entry.target);
    }
  }, { rootMargin: "0px 0px -5% 0px" });

  function observe(element) {
    if (element.classList.contains("halo-scroll-reveal")) return;
    let index = 0;
    for (let sibling = element.previousElementSibling; sibling && index < 3; sibling = sibling.previousElementSibling) {
      if (sibling.matches(selector)) index++;
    }
    element.classList.add("halo-scroll-reveal");
    element.style.setProperty("--halo-reveal-delay", `${index * 55}ms`);
    observer.observe(element);
  }

  document.querySelectorAll(selector).forEach(observe);

  // Search, filters and catalogue refresh can replace cards after startup.
  const catalogue = document.querySelector("#library-results");
  const catalogueObserver = catalogue && new MutationObserver(records => {
    for (const record of records) {
      for (const node of record.addedNodes) {
        if (!(node instanceof Element)) continue;
        if (node.matches(selector)) observe(node);
        node.querySelectorAll(selector).forEach(observe);
      }
      for (const node of record.removedNodes) {
        if (!(node instanceof Element) || node.isConnected) continue;
        observer.unobserve(node);
        node.querySelectorAll(".halo-scroll-reveal").forEach(element => observer.unobserve(element));
      }
    }
  });
  catalogueObserver?.observe(catalogue, { childList: true, subtree: true });

  reduceMotion.addEventListener?.("change", event => {
    if (event.matches) {
      observer.disconnect();
      catalogueObserver?.disconnect();
      document.documentElement.classList.remove("halo-motion-enabled");
      document.querySelectorAll(".halo-scroll-reveal").forEach(element => {
        element.classList.remove("halo-scroll-reveal", "halo-scroll-visible");
        element.style.removeProperty("--halo-reveal-delay");
      });
    }
  });
})();
