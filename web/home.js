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

// One ornament travels between the opening, the text wordmark, and the desktop poster.
const haloAnchor = document.querySelector(".home-halo-anchor");
const homeHalo = document.querySelector("#home-travelling-halo");
const haloDock = homeHeader?.querySelector(".halo-nav-brand");
const desktopHaloAnchor = document.querySelector(".desktop-halo-anchor");

if (haloAnchor && homeHalo && haloDock) {
  let layoutFrame = 0;
  let remeasure = true;
  let layout = null;
  let drawnScroll = null;
  let lastPlacement = performance.now();
  const unit = value => Math.max(0, Math.min(1, value));
  const ease = value => value * value * (3 - 2 * value);
  const mix = (start, end, amount) => start + (end - start) * amount;

  function placeHalo(timestamp = performance.now()) {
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
    const targetScroll = unit(window.scrollY / endAt);
    // Follow scrolling down directly. When returning from the header, ease a
    // fast reverse gesture for ~250 ms without detaching from the same anchor.
    const delta = Math.min(32, Math.max(8, timestamp - lastPlacement));
    lastPlacement = timestamp;
    if (motion.matches || drawnScroll === null || targetScroll >= drawnScroll ||
        drawnScroll - targetScroll <= .015) {
      drawnScroll = targetScroll;
    } else {
      drawnScroll = mix(drawnScroll, targetScroll, 1 - Math.exp(-delta / 58));
    }
    const t = drawnScroll;
    const progress = motion.matches ? (t >= .78 ? 1 : 0) : ease(t);
    const heroSettled = progress === 1;
    let position = heroSettled ? "navbar" : "hero";
    let scale = mix(1, start.dockScale, progress);
    const targetX = start.dockX - start.width * start.dockScale / 2;
    let x = mix(start.left, targetX, progress);
    let y = progress === 0 && motion.matches
      ? start.top - window.scrollY
      : mix(start.top, start.dockY, motion.matches ? progress : t);

    if (heroSettled && desktopHaloAnchor) {
      const poster = desktopHaloAnchor.getBoundingClientRect();
      const view = window.innerHeight;
      const headerBottom = homeHeader.getBoundingClientRect().bottom;
      const center = poster.top + poster.height / 2;
      // Dock only in the comfortable viewport band, and clear the sticky bar
      // before the poster passes under it in either scroll direction.
      const closeness = poster.width && poster.height ? Math.min(
        unit((view * .9 - center) / (view * .23)),
        unit((center - headerBottom - poster.height / 2 - 8) / Math.min(120, view * .18))
      ) : 0;
      const handoff = motion.matches ? Number(closeness >= .46) : ease(closeness);
      if (handoff > 0) {
        position = "download";
        const posterScale = Math.min(1, poster.width / start.width, poster.height / start.height);
        scale = mix(scale, posterScale, handoff);
        x = mix(x, poster.left + (poster.width - start.width * posterScale) / 2, handoff);
        y = mix(y, poster.top + (poster.height - start.height * posterScale) / 2, handoff);
      }
    }

    homeHalo.style.transform = `translate3d(${x}px,${y}px,0) scale(${scale})`;
    if (homeHalo.dataset.position !== position) {
      homeHalo.dataset.position = position;
      homeHalo.dataset.docked = String(position === "navbar");
    }
    if (t !== targetScroll) scheduleHalo();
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
const consoleScreen = consolePanel.querySelector(".screen");
let entranceObserver;
let dispatching = false;

function finishDemoEntrance() {
  entranceObserver?.disconnect();
  delete consoleScreen.dataset.demoIntro;
}

if (!motion.matches && "IntersectionObserver" in window) {
  // Opacity lets the real text reserve its final space and remain accessible.
  // Splitting only at spaces keeps each word intact when a narrow line wraps.
  const introLines = [
    [consoleScreen.querySelector(".screen-task")],
    ...Array.from(stages.values(), row => Array.from(row.querySelectorAll("span"))),
    [output]
  ];
  let delay = 180;
  for (const line of introLines) {
    for (const element of line) {
      for (const node of [...element.childNodes]) {
        if (node.nodeType !== Node.TEXT_NODE || !node.textContent.trim()) continue;
        node.replaceWith(...node.textContent.split(/(\s+)/).filter(Boolean).map(word => {
          if (!word.trim()) return document.createTextNode(word);
          const token = document.createElement("span");
          token.className = "demo-token";
          token.style.setProperty("--demo-token-delay", delay + "ms");
          token.textContent = word;
          delay += 38;
          return token;
        }));
      }
    }
    delay += 65;
  }

  consoleScreen.dataset.demoIntro = "waiting";
  entranceObserver = new IntersectionObserver(entries => {
    if (!entries.some(entry => entry.intersectionRatio >= .5)) return;
    entranceObserver.disconnect();
    consoleScreen.dataset.demoIntro = "typing";
  }, { threshold: .5 });
  entranceObserver.observe(consoleScreen);
  motion.addEventListener("change", event => {
    if (event.matches) finishDemoEntrance();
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
  row.dataset.demoLine = "shown";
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
