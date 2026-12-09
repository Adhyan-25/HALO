"use strict";

const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
const homeHeader = document.querySelector(".home-page > .site-header");
if (homeHeader) {
  const setHomeHeaderHeight = () => {
    const height = Math.floor(homeHeader.getBoundingClientRect().height);
    if (height > 0) document.documentElement.style.setProperty("--home-header-height", height + "px");
  };
  setHomeHeaderHeight();
  if (typeof ResizeObserver === "function") new ResizeObserver(setHomeHeaderHeight).observe(homeHeader);
}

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
    rows: [["local", "passed", "RETURNED"], ["check", "failed", "NEEDS RETRY"]]
  },
  cloud: {
    delay: 530, phase: "cloud",
    rows: [["cloud", "active", "RETRYING"]]
  },
  complete: {
    delay: 650, phase: "complete",
    rows: [["cloud", "passed", "CHECKED"]],
    message: "Task completed. Model assessment passed."
  },
  failed: {
    delay: 500, phase: "failed",
    rows: [["cloud", "idle", "SKIPPED"]],
    message: "Local route needs help. HALO can escalate the task."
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
