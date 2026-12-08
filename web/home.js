"use strict";

const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
const progress = document.querySelector(".scroll-progress");
const steps = Array.from(document.querySelectorAll(".journey-step"));
const stageLinks = Array.from(document.querySelectorAll(".route-index a"));
const homeBrand = document.querySelector(".home-brand");
const brandSlot = document.querySelector(".brand-slot");
const heroBrandSlot = document.querySelector(".hero-brand-slot");
const headerInner = document.querySelector(".header-inner");
let homeBrandInHeader = false;

function placeHomeBrand(inHeader) {
  const target = inHeader ? headerInner : document.querySelector(".hero-copy");
  const anchor = inHeader ? brandSlot : heroBrandSlot;
  if (!homeBrand || homeBrand.parentElement === target) return;
  const from = homeBrand.getBoundingClientRect();
  target.insertBefore(homeBrand, anchor);
  homeBrand.classList.toggle("home-brand-in-nav", inHeader);
  brandSlot.hidden = inHeader;
  heroBrandSlot.hidden = !inHeader;
  const to = homeBrand.getBoundingClientRect();
  if (motion.matches) return;
  homeBrand.style.transition = "none";
  homeBrand.style.transform = `translate(${from.left - to.left}px, ${from.top - to.top}px)`;
  requestAnimationFrame(() => {
    homeBrand.style.transition = "transform .48s cubic-bezier(.2,.7,.2,1)";
    homeBrand.style.transform = "";
  });
}

if ("IntersectionObserver" in window) {
  const reveal = new IntersectionObserver(entries => {
    for (const { isIntersecting, target } of entries) {
      target.classList.toggle("visible", isIntersecting);
    }
  }, { threshold: 0.08, rootMargin: "0px 0px -5% 0px" });

  for (const item of document.querySelectorAll(".reveal")) {
    item.classList.add("reveal-ready");
    const siblings = item.parentElement.querySelectorAll(":scope > .reveal");
    item.style.setProperty("--reveal-delay", `${Math.min(Array.from(siblings).indexOf(item), 4) * 65}ms`);
    reveal.observe(item);
  }
}

let scrollFrame = 0;
function updateScroll() {
  scrollFrame = 0;
  const scrollRange = document.documentElement.scrollHeight - window.innerHeight;
  const amount = scrollRange > 0 ? Math.min(1, Math.max(0, window.scrollY / scrollRange)) : 0;
  progress.style.transform = `scaleX(${amount})`;
  const shouldMoveBrand = homeBrandInHeader ? window.scrollY > 78 : window.scrollY > 122;
  if (shouldMoveBrand !== homeBrandInHeader) {
    homeBrandInHeader = shouldMoveBrand;
    placeHomeBrand(homeBrandInHeader);
  }

  let current = 0;
  steps.forEach((step, index) => {
    if (step.getBoundingClientRect().top < window.innerHeight * 0.55) current = index;
  });
  steps.forEach((step, index) => {
    const active = index === current;
    step.classList.toggle("active", active);
    const link = stageLinks[index];
    link.parentElement.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "step");
    else link.removeAttribute("aria-current");
  });
}

function scheduleScroll() {
  if (!scrollFrame) scrollFrame = window.requestAnimationFrame(updateScroll);
}
window.addEventListener("scroll", scheduleScroll, { passive: true });
window.addEventListener("resize", scheduleScroll);
updateScroll();

const consolePanel = document.querySelector("#console");
const policy = document.querySelector("#sample-policy");
const policyTrigger = document.querySelector("#sample-policy-trigger");
const policyLabel = document.querySelector("#sample-policy-label");
const policyMenu = document.querySelector("#sample-policy-menu");
const policyOptions = Array.from(policyMenu.querySelectorAll('[role="option"]'));
const dispatch = document.querySelector("#dispatch");
const output = document.querySelector(".screen-output");
const stages = new Map(Array.from(consolePanel.querySelectorAll("[data-stage]"), row => [row.dataset.stage, row]));
const transitions = {
  local: {
    delay: 400, phase: "local",
    rows: [["local", "active", "RUNNING"]]
  },
  check: {
    delay: 520, phase: "check",
    rows: [["local", "passed", "RETURNED"], ["check", "failed", "[S3] MISSING"]]
  },
  cloud: {
    delay: 530, phase: "cloud",
    rows: [["cloud", "active", "RETRYING"]]
  },
  complete: {
    delay: 650, phase: "complete",
    rows: [["cloud", "passed", "CHECKED"]],
    message: "Brief verified. Sources [S1–S3] accounted for."
  },
  failed: {
    delay: 500, phase: "failed",
    rows: [["cloud", "idle", "SKIPPED"]],
    message: "Run stopped. Required citation [S3] is missing."
  }
};

function setStage(name, state, status) {
  const row = stages.get(name);
  row.dataset.state = state;
  row.querySelector("b").textContent = status;
}

function wait(ms) {
  return new Promise(resolve => window.setTimeout(resolve, ms));
}

let dispatching = false;
async function showSample() {
  if (dispatching) return;
  dispatching = true;
  dispatch.setAttribute("aria-disabled", "true");
  policy.disabled = true;
  policyTrigger.disabled = true;
  const localOnly = policy.value === "local";
  const path = localOnly ? ["local", "check", "failed"] : ["local", "check", "cloud", "complete"];
  consolePanel.dataset.phase = "ready";
  setStage("local", "idle", "STANDBY");
  setStage("check", "idle", "QUEUED");
  setStage("cloud", "idle", localOnly ? "SKIPPED" : "IF NEEDED");
  output.textContent = "Sample dispatched.";

  for (const name of path) {
    const step = transitions[name];
    if (!motion.matches) await wait(step.delay);
    consolePanel.dataset.phase = step.phase;
    step.rows.forEach(row => setStage(...row));
    if (step.message) output.textContent = step.message;
  }
  policy.disabled = false;
  policyTrigger.disabled = false;
  dispatch.removeAttribute("aria-disabled");
  dispatching = false;
}

function closePolicyMenu(returnFocus = false) {
  policyMenu.hidden = true;
  policyTrigger.setAttribute("aria-expanded", "false");
  if (returnFocus) policyTrigger.focus();
}

function openPolicyMenu() {
  if (policyTrigger.disabled) return;
  policyMenu.hidden = false;
  policyTrigger.setAttribute("aria-expanded", "true");
  policyOptions.find(option => option.dataset.policy === policy.value)?.focus();
}

policyTrigger.addEventListener("click", () => policyMenu.hidden ? openPolicyMenu() : closePolicyMenu());
policyTrigger.addEventListener("keydown", event => {
  if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault(); openPolicyMenu(); }
});
policyOptions.forEach((option, index) => {
  option.addEventListener("click", () => {
    policy.value = option.dataset.policy;
    policyLabel.textContent = option.textContent;
    policyOptions.forEach(item => item.setAttribute("aria-selected", String(item === option)));
    closePolicyMenu(true);
  });
  option.addEventListener("keydown", event => {
    if (event.key === "Escape") { event.preventDefault(); closePolicyMenu(true); }
    else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const direction = event.key === "ArrowDown" ? 1 : -1;
      policyOptions[(index + direction + policyOptions.length) % policyOptions.length].focus();
    } else if (event.key === "Enter" || event.key === " ") { event.preventDefault(); option.click(); }
  });
});
document.addEventListener("pointerdown", event => {
  if (!event.target.closest(".policy-picker")) closePolicyMenu();
});

dispatch.addEventListener("click", showSample);
document.querySelector(".dispatch-control").hidden = false;
