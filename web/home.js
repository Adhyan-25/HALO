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

// One ornament travels between a stable hero anchor and the text wordmark.
const haloAnchor = document.querySelector(".home-halo-anchor");
const homeHalo = document.querySelector("#home-travelling-halo");
const haloDock = homeHeader?.querySelector(".halo-nav-brand");

if (haloAnchor && homeHalo && haloDock) {
  let layoutFrame = 0;
  let remeasure = true;
  let layout = null;

  function placeHalo() {
    layoutFrame = 0;
    if (remeasure) {
      const anchor = haloAnchor.getBoundingClientRect();
      const dock = haloDock.getBoundingClientRect();
      if (!anchor.width || !anchor.height || !dock.width) return;
      layout = {
        left: anchor.left, top: anchor.top + window.scrollY, width: anchor.width, height: anchor.height,
        dockX: dock.left + dock.width / 2, dockY: dock.top + 1,
        dockScale: Math.min(1, dock.width / anchor.width, 14 / anchor.height),
      };
      homeHalo.style.width = anchor.width + "px";
      homeHalo.style.height = anchor.height + "px";
      remeasure = false;
    }
    if (!layout) return;
    const start = layout;
    const endAt = Math.max(110, start.top - start.dockY);
    const t = Math.max(0, Math.min(1, window.scrollY / endAt));
    const progress = motion.matches ? (t >= .78 ? 1 : 0) : t * t * (3 - 2 * t);
    const settled = progress === 1;
    const scale = 1 + (start.dockScale - 1) * progress;
    const targetX = start.dockX - start.width * start.dockScale / 2;
    const x = start.left + (targetX - start.left) * progress;
    const y = progress === 0 && motion.matches
      ? start.top - window.scrollY
      : start.top + (start.dockY - start.top) * (motion.matches ? progress : t);
    homeHalo.style.transform = `translate3d(${x}px,${y}px,0) scale(${scale})`;
    if ((homeHalo.dataset.docked === "true") !== settled) {
      homeHalo.dataset.docked = String(settled);
      homeHalo.dispatchEvent(new Event("halo:dock-change"));
    }
  }

  function scheduleHalo() {
    if (!layoutFrame) layoutFrame = requestAnimationFrame(placeHalo);
  }
  function resizeHalo() {
    remeasure = true;
    scheduleHalo();
  }

  document.body.append(homeHalo);
  homeHalo.classList.add("home-halo-travel");
  homeHalo.setAttribute("aria-hidden", "true");
  placeHalo();
  homeHalo.dispatchEvent(new Event("halo:dock-change"));
  addEventListener("scroll", scheduleHalo, { passive: true });
  addEventListener("resize", resizeHalo);
  motion.addEventListener("change", scheduleHalo);
  if (typeof ResizeObserver === "function") {
    const observer = new ResizeObserver(resizeHalo);
    observer.observe(haloAnchor);
    observer.observe(haloDock);
  }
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
const introLines = [consolePanel.querySelector(".screen-task"), ...stages.values(), output];
let entranceObserver;
let entranceTimers = [];
let dispatching = false;
function showDemoLine(line) {
  line.dataset.demoLine = "shown";
}
function finishDemoEntrance() {
  entranceObserver?.disconnect();
  entranceTimers.forEach(timer => window.clearTimeout(timer));
  entranceTimers = [];
  introLines.forEach(showDemoLine);
}

if (!motion.matches && "IntersectionObserver" in window) {
  introLines.forEach(line => { line.dataset.demoLine = "pending"; });
  entranceObserver = new IntersectionObserver(entries => {
    if (!entries.some(entry => entry.isIntersecting)) return;
    entranceObserver.disconnect();
    entranceTimers = introLines.map((line, index) =>
      window.setTimeout(() => showDemoLine(line), 260 + index * 145));
  }, { threshold: .18 });
  entranceObserver.observe(consolePanel.querySelector(".screen"));
  motion.addEventListener?.("change", event => {
    if (event.matches && !dispatching) finishDemoEntrance();
  });
}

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
    message: "Local check failed. Cloud retry skipped."
  }
};

function setStage(name, state, status) {
  const row = stages.get(name);
  row.dataset.state = state;
  row.querySelector("b").textContent = status;
  showDemoLine(row);
}

function wait(ms) {
  return new Promise(resolve => window.setTimeout(resolve, ms));
}

async function showSample() {
  if (dispatching) return;
  dispatching = true;
  dispatch.setAttribute("aria-disabled", "true");
  policy.disabled = true;
  policyTrigger.disabled = true;
  const localOnly = policy.value === "local";
  const path = localOnly ? ["local", "check", "failed"] : ["local", "check", "cloud", "complete"];
  finishDemoEntrance();
  consolePanel.dataset.phase = "ready";
  for (const row of stages.values()) {
    row.dataset.demoLine = "pending";
    delete row.dataset.state;
    row.querySelector("b").textContent = "";
  }
  setStage("input", "passed", "RECEIVED");
  output.textContent = "Sample dispatched. Simulating routing…";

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
