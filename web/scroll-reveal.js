(() => {
  "use strict";

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (reduceMotion.matches || !("IntersectionObserver" in window)) return;

  const selectors = [
    ".home-page .reveal",
    ".home-page .receipt-strip",
    ".home-page .journey-step",
    ".home-page .setup-card",
    ".home-page .status-card",
    ".home-page .faq-list details",
    ".why-halo-page .minimal-title",
    ".why-halo-page .minimal-disclosure",
    ".why-halo-page .minimal-detail > *",
    ".guide-page .minimal-title",
    ".guide-page .guide-download",
    ".guide-page .minimal-disclosure",
    ".guide-page .minimal-detail > *",
    ".guide-page .setup-steps li",
    ".guide-page .cloud-card",
    ".guide-page .provider-card",
    ".guide-page .local-card",
    ".guide-page .task-slip",
    ".guide-page .task-details",
    ".guide-page .update-card",
    ".account-page .minimal-title",
    ".account-page .account-panel",
    ".admin-page .minimal-title",
    ".admin-page .admin-card"
  ];
  const targets = [...new Set(document.querySelectorAll(selectors.join(",")))];
  if (!targets.length) return;

  document.documentElement.classList.add("halo-motion-enabled");
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      entry.target.classList.toggle("halo-scroll-visible", entry.isIntersecting);
    }
  }, { threshold: 0.08, rootMargin: "0px 0px -7% 0px" });

  const delayFor = element => {
    const siblings = [...element.parentElement.children].filter(node =>
      node.matches(selectors.join(","))
    );
    return Math.min(Math.max(0, siblings.indexOf(element)) * 75, 225);
  };

  targets.forEach(element => {
    element.classList.add("halo-scroll-reveal");
    element.style.setProperty("--halo-reveal-delay", `${delayFor(element)}ms`);
    observer.observe(element);
  });

  reduceMotion.addEventListener?.("change", event => {
    if (event.matches) {
      observer.disconnect();
      document.documentElement.classList.remove("halo-motion-enabled");
      targets.forEach(element => {
        element.classList.remove("halo-scroll-reveal", "halo-scroll-visible");
        element.style.removeProperty("--halo-reveal-delay");
      });
    }
  });
})();
