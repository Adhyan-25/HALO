"use strict";

const guideRevealTargets = document.querySelectorAll(
  ".guide-hero-copy, .guide-stamp, .guide-section-heading, .path-tabs, .setup-steps li, .runtime-note, .cloud-card, .provider-card, .note-strip, .local-card, .task-slip, .task-details, .file-grid > div, .privacy-foot, .update-card, .troubleshooting-layout > div, .trouble-list details"
);

if ("IntersectionObserver" in window && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const guideReveal = new IntersectionObserver(entries => {
    for (const { isIntersecting, target } of entries) {
      target.classList.toggle("guide-visible", isIntersecting);
    }
  }, { threshold: 0.08, rootMargin: "0px 0px -5% 0px" });

  const siblingPositions = new Map();
  for (const item of guideRevealTargets) {
    const parent = item.parentElement;
    const position = siblingPositions.get(parent) || 0;
    siblingPositions.set(parent, position + 1);
    item.style.setProperty("--guide-reveal-delay", `${Math.min(position, 4) * 65}ms`);
    item.classList.add("guide-reveal-ready");
    guideReveal.observe(item);
  }
}
