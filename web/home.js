"use strict";
const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
const steps = [...document.querySelectorAll(".journey-step")];
const art = document.querySelector(".routing-art");
const progress = document.querySelector(".scroll-progress");
const journey = document.querySelector(".journey");
let queued = false;
// Content is visible when scripting or IntersectionObserver is unavailable.
if ("IntersectionObserver" in window) {
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) {
        entry.target.classList.add("visible");
        observer.unobserve(entry.target);
      }
    }
  }, { threshold: 0.12 });
  for (const item of document.querySelectorAll(".reveal")) {
    item.classList.add("reveal-ready");
    observer.observe(item);
  }
}
function updateScroll() {
  const range = document.documentElement.scrollHeight - window.innerHeight;
  progress.style.transform = `scaleX(${range > 0 ? window.scrollY / range : 0})`;
  art.style.setProperty("--drift", motion.matches ? "0px" : `${Math.min(window.scrollY * 0.055, 38)}px`);
  const rect = journey.getBoundingClientRect();
  const amount = Math.max(0, Math.min(1, (window.innerHeight * 0.5 - rect.top) / Math.max(1, rect.height - window.innerHeight * 0.5)));
  journey.style.setProperty("--journey-progress", amount);
  let active = 0;
  steps.forEach((step, index) => {
    if (step.getBoundingClientRect().top < window.innerHeight * 0.65) active = index;
  });
  steps.forEach((step, index) => step.classList.toggle("active", index === active));
  queued = false;
}
function scheduleScroll() {
  if (!queued) {
    queued = true;
    requestAnimationFrame(updateScroll);
  }
}
window.addEventListener("scroll", scheduleScroll, { passive: true });
window.addEventListener("resize", scheduleScroll);
motion.addEventListener("change", scheduleScroll);
updateScroll();
