"use strict";

const workbench = document.querySelector("#home-workbench");
const form = document.querySelector("#home-draft");
const promptField = document.querySelector("#home-prompt");

// The static preview links to a different origin, which cannot read this tab's draft.
if (workbench.origin === location.origin) {
  form.hidden = false;
  promptField.addEventListener("input", () => {
    promptField.setCustomValidity(promptField.value.trim() ? "" : "Enter a prompt to continue.");
  });
  promptField.addEventListener("keydown", event => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    form.requestSubmit();
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    try {
      sessionStorage.setItem("halo-home-draft", promptField.value);
    } catch {
      document.querySelector("#draft-error").hidden = false;
      promptField.select();
      return;
    }
    location.assign(workbench.href);
  });
}

const routingDemo = document.querySelector("#routing-demo");
function openLinkedRoutingDemo() {
  if (location.hash !== "#routing-demo") return;
  routingDemo.open = true;
  routingDemo.scrollIntoView();
}
openLinkedRoutingDemo();
window.addEventListener("hashchange", openLinkedRoutingDemo);

const policy = document.querySelector("#sample-policy");
const steps = document.querySelector(".screen-log");
const output = document.querySelector(".screen-output");
document.querySelector(".demo-controls").hidden = false;
policy.addEventListener("change", () => {
  steps.hidden = true;
  output.textContent = "";
});
document.querySelector("#dispatch").addEventListener("click", () => {
  const localOnly = policy.value === "local";
  document.querySelector("#retry-result").textContent = localOnly
    ? "The local-only policy stops here."
    : "A connected cloud model fills in the missing steps.";
  output.textContent = localOnly
    ? "Local check failed. Cloud retry skipped."
    : "Task completed. Model assessment passed.";
  steps.hidden = false;
});

const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
const homeHeader = document.querySelector(".home-page > .halo-header");

// One ornament travels between the opening, the text wordmark, and the desktop poster.
const haloAnchor = document.querySelector(".home-halo-anchor");
const homeHalo = document.querySelector("#home-travelling-halo");
const haloDock = homeHeader?.querySelector(".halo-nav-brand");
const desktopHaloAnchor = document.querySelector(".desktop-halo-anchor");

if (haloAnchor && homeHalo && haloDock) {
  let layoutFrame = 0;
  let remeasure = true;
  let layout = null;
  let streamVisible = false;
  let ribbon;
  let previousPhase, previousY, catchUp;
  let lastScrollInput = -Infinity;
  const catchUpMs = 520;
  const forcedColors = matchMedia("(forced-colors: active)");
  const unit = value => Math.max(0, Math.min(1, value));
  const ease = value => value * value * (3 - 2 * value);
  const mix = (start, end, amount) => start + (end - start) * amount;

  function placeHalo() {
    layoutFrame = 0;
    if (remeasure) {
      const headerHeight = homeHeader.getBoundingClientRect().height;
      document.documentElement.style.setProperty("--home-header-height", headerHeight + "px");
      const anchor = haloAnchor.getBoundingClientRect();
      const dock = haloDock.getBoundingClientRect();
      const crownHeight = parseFloat(getComputedStyle(haloDock, "::before").height) || 18;
      if (!anchor.width || !anchor.height || !dock.width) return;
      layout = {
        left: anchor.left, top: anchor.top + window.scrollY, width: anchor.width, height: anchor.height,
        headerHeight, dockX: dock.left + dock.width / 2, dockY: dock.top + 1,
        dockScale: Math.min(1, crownHeight / anchor.height),
      };
      homeHalo.style.width = anchor.width + "px";
      homeHalo.style.height = anchor.height + "px";
      remeasure = false;
    }
    if (!layout) return;
    const start = layout;
    const staticMotion = motion.matches || forcedColors.matches;
    const travel = start.top - start.dockY;
    const endAt = staticMotion ? Math.max(110, travel) : Math.max(300, travel * 1.5);
    const t = unit(window.scrollY / endAt);
    const progress = staticMotion ? (t >= .78 ? 1 : 0) : ease(t);
    const heroSettled = progress === 1;
    let position = heroSettled ? "navbar" : "hero";
    let scale = mix(1, start.dockScale, progress);
    const targetX = start.dockX - start.width * start.dockScale / 2;
    let x = mix(start.left, targetX, progress);
    let y = progress === 0 && staticMotion
      ? start.top - window.scrollY
      : mix(start.top, start.dockY, staticMotion ? progress : t);
    const hero = { left: start.left, top: start.top, width: start.width, height: start.height };
    const dock = {
      left: targetX, top: start.dockY, width: start.width * start.dockScale, height: start.height * start.dockScale,
    };
    let posterTarget, posterProgress = 0;
    let opacity = 1;
    if (heroSettled && desktopHaloAnchor) {
      const poster = desktopHaloAnchor.getBoundingClientRect();
      const view = window.innerHeight;
      const center = poster.top + poster.height / 2;
      // Dock only in the comfortable viewport band, and clear the sticky bar
      // before the poster passes under it in either scroll direction.
      const entryStart = view * (staticMotion ? .9 : .98);
      const entryRange = view * (staticMotion ? .23 : .31);
      const exitStart = start.headerHeight + 8;
      // The outgoing runway must leave room for a fully settled poster on short screens.
      const exitRange = staticMotion ? 48 : Math.min(58, Math.max(42, (view - start.headerHeight) * .075));
      const closeness = poster.width && poster.height ? Math.min(
        unit((entryStart - center) / entryRange),
        unit((poster.top - exitStart) / exitRange)
      ) : 0;
      posterProgress = staticMotion ? Number(closeness >= .46) : ease(closeness);
      const posterScale = Math.min(1, poster.width / start.width, poster.height / start.height);
      posterTarget = {
        left: poster.left + (poster.width - start.width * posterScale) / 2,
        top: poster.top + (poster.height - start.height * posterScale) / 2,
        width: start.width * posterScale,
        height: start.height * posterScale,
      };
      if (posterProgress > 0) {
        position = "download";
        // Keep the intervening text readable while the ring crosses the page.
        opacity = 1 - .86 * Math.sin(Math.PI * posterProgress);
        scale = mix(scale, posterScale, posterProgress);
        x = mix(x, posterTarget.left, posterProgress);
        y = mix(y, posterTarget.top, posterProgress);
      }
    }

    const stream = window.haloParticleStream;
    const phase = progress + posterProgress;
    const scrollY = window.scrollY;
    const delta = Math.abs(scrollY - previousY);
    let visualPhase = phase;
    if (!staticMotion && stream?.render) {
      const now = performance.now();
      if (catchUp && catchUp.to !== phase) {
        visualPhase = mix(catchUp.from, catchUp.to, ease(unit((now - catchUp.start) / catchUpMs)));
        catchUp = null;
      }
      // A coarse wheel step can skip the part where the destination ring forms.
      const skipped = Math.abs(phase - previousPhase);
      if (now - lastScrollInput < 240 && delta > 0 && delta <= Math.max(350, window.innerHeight * .58)
          && Number.isInteger(phase) && skipped >= .35 && skipped <= 1) {
        catchUp = { from: visualPhase === phase ? previousPhase : visualPhase, to: phase, start: now - 16 };
      }
      if (catchUp) {
        const elapsed = unit((now - catchUp.start) / catchUpMs);
        visualPhase = mix(catchUp.from, catchUp.to, ease(elapsed));
        if (elapsed === 1) catchUp = null;
        else scheduleHalo();
      } else visualPhase = phase;
    } else catchUp = null;
    previousPhase = phase;
    previousY = scrollY;
    const posterFlight = visualPhase > 1;
    const [from, to] = posterFlight ? [dock, posterTarget] : [hero, dock];
    const amount = posterFlight ? visualPhase - 1 : visualPhase;
    let docked = position === "navbar";
    const inFlight = !staticMotion && to && amount > 0 && amount < 1;
    if (inFlight && !streamVisible) ribbon = homeHalo.captureHaloRibbon?.();
    const flying = inFlight && stream?.render({
      from, to, progress: amount, sourceShape: posterFlight ? stream.crownShape : ribbon,
      targetShape: posterFlight ? ribbon : stream.crownShape,
    });
    if (flying) {
      streamVisible = true;
      // Dissolve the real artwork at each end rather than flying a second halo.
      const departure = amount < .5;
      const endpoint = departure ? from : to;
      opacity = departure ? 1 - ease(unit(amount / .14)) : ease(unit((amount - .86) / .14));
      position = endpoint === dock ? "navbar" : endpoint === hero ? "hero" : "download";
      x = endpoint.left;
      y = endpoint.top;
      scale = endpoint.width / start.width;
      docked = endpoint === dock;
    } else if (streamVisible) {
      stream?.clear();
      streamVisible = false;
      ribbon = null;
    }
    if (homeHalo.hasAttribute("data-streaming") !== Boolean(flying)) {
      homeHalo.toggleAttribute("data-streaming", Boolean(flying));
      homeHalo.dispatchEvent(new Event("halo:dock-change"));
    }
    homeHalo.style.opacity = opacity;
    homeHalo.style.transform = `translate3d(${x}px,${y}px,0) scale(${scale})`;
    homeHalo.dataset.position = position;
    const dockState = String(docked);
    if (homeHalo.dataset.docked !== dockState) {
      homeHalo.dataset.docked = dockState;
      homeHalo.dispatchEvent(new Event("halo:dock-change"));
    }
  }

  function scheduleHalo() {
    if (!layoutFrame) layoutFrame = requestAnimationFrame(placeHalo);
  }
  function resizeHalo() {
    remeasure = true;
    catchUp = null;
    previousY = undefined;
    scheduleHalo();
  }
  function trackScrollInput(event) {
    if (event.isTrusted) lastScrollInput = performance.now();
  }

  document.body.append(homeHalo);
  homeHalo.classList.add("home-halo-travel");
  homeHalo.setAttribute("aria-hidden", "true");
  placeHalo();
  addEventListener("scroll", scheduleHalo, { passive: true });
  addEventListener("wheel", trackScrollInput, { passive: true });
  addEventListener("touchmove", trackScrollInput, { passive: true });
  addEventListener("pageshow", resizeHalo);
  addEventListener("resize", resizeHalo);
  motion.addEventListener("change", scheduleHalo);
  forcedColors.addEventListener("change", scheduleHalo);
  if (typeof ResizeObserver === "function") {
    const observer = new ResizeObserver(resizeHalo);
    observer.observe(haloAnchor);
    observer.observe(haloDock);
    observer.observe(haloAnchor.parentElement);
    observer.observe(form);
    observer.observe(homeHeader);
  }
}
