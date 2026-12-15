"use strict";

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

const homeStream = (() => {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const contrast = matchMedia("(forced-colors: active)");
  const enabled = () => !reduced.matches && !contrast.matches;
  const clamp = (value) => Math.max(0, Math.min(1, value));
  const ease = (value) => value * value * (3 - 2 * value);
  const mix = (a, b, t) => a + (b - a) * t;
  const dotCount = 104;
  const dockStart = .92;
  const dots = Array.from({ length: dotCount }, (_, i) => ({
    angle: i / dotCount * 2 * Math.PI,
    lag: ((i * 17) % 37) / 36 * .20,
    lane: ((i * 31) % 29) / 28 - .5,
    size: .76 + ((i * 11) % 13) / 31,
  }));
  let canvas;
  let context;
  let width = 0;
  let height = 0;
  let ratio = 1;

  function dispose() {
    canvas?.remove();
    canvas = context = null;
    width = height = 0;
  }

  function dimensions() {
    const w = document.documentElement.clientWidth;
    const h = document.documentElement.clientHeight;
    if (w !== width || h !== height) {
      width = w;
      height = h;
      ratio = Math.min(1.5, window.devicePixelRatio || 1);
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
    }
  }

  function ensureCanvas() {
    if (canvas) return true;
    canvas = document.createElement("canvas");
    canvas.className = "halo-particle-stream";
    canvas.setAttribute("aria-hidden", "true");
    context = canvas.getContext?.("2d");
    if (!context) { dispose(); return false; }
    document.body.append(canvas);
    return true;
  }

  // Geometry of the actual halo-wordmark.svg image, fitted to the dock box.
  function crownShape(angle, lane, box) {
    const scale = Math.min(box.width / 96, box.height / 58);
    const x = Math.cos(angle) * (44.5 + lane * 2);
    const y = Math.sin(angle) * (10.5 + lane * 2);
    const roll = -32 * Math.PI / 180;
    return [(x * Math.cos(roll) - y * Math.sin(roll)) * scale / box.width,
      (x * Math.sin(roll) + y * Math.cos(roll)) * scale / box.height];
  }
  function paint({ from, to, progress, sourceShape, targetShape }) {
    if (!enabled() || !(progress > 0 && progress < 1)) {
      dispose();
      return false;
    }
    if (!ensureCanvas()) return false;
    dimensions();
    context.clearRect(0, 0, width, height);
    const dark = document.documentElement.dataset.theme === "dark";
    const palette = dark ? ["#ffc969", "#fff0b5", "#db8c2e"] : ["#9b5719", "#bf8124", "#e6b951"];
    const cx = from.left + from.width / 2, cy = from.top + from.height / 2;
    const tx = to.left + to.width / 2, ty = to.top + to.height / 2;
    const anchored = Boolean(sourceShape || targetShape);
    const fadeOut = anchored ? .86 : dockStart;
    const dock = ease(clamp((progress - fadeOut) / (1 - fadeOut)));
    const overall = ease(clamp(progress / (anchored ? .14 : .035))) * (1 - dock);
    const distance = Math.hypot(tx - cx, ty - cy) || 1;
    const arc = Math.min(42, distance * .18);
    dots.forEach(({ angle, lag, lane, size }, i) => {
      // Hold the first ellipse, then weave the same squares into the second.
      // All packets are in their exact final ring positions by .78.
      const t = ease(clamp((progress - (anchored ? .01 : .16) - lag) / (anchored ? .61 : .42)));
      const bend = Math.sin(Math.PI * t);
      const pinch = 1 - bend * .69;
      const widthAt = mix(from.width, to.width, t);
      const heightAt = mix(from.height, to.height, t);
      const theta = angle + bend * (.34 + lane * 1.4);
      const radius = 1 + lane * (.06 + bend * .35);
      const localX = Math.cos(theta) * widthAt * .39 * pinch * radius;
      const localY = Math.sin(theta) * heightAt * .18 * pinch * radius - localX * .16;
      let offsetX = localX, offsetY = localY;
      if (anchored) {
        const start = sourceShape?.(theta, lane, from) ?? crownShape(theta, lane, from);
        const end = targetShape?.(theta, lane, to) ?? crownShape(theta, lane, to);
        offsetX = mix(start[0] * from.width, end[0] * to.width, t) * pinch;
        offsetY = mix(start[1] * from.height, end[1] * to.height, t) * pinch;
      }
      const x = mix(cx, tx, t) + offsetX + bend * ((cy - ty) / distance * arc + lane * 33);
      const y = mix(cy, ty, t) + offsetY + bend * ((tx - cx) / distance * arc + lane * 19);
      const pixel = size * Math.max(.53, Math.min(2.45, widthAt / 54)) * (1 + .18 * bend);
      context.fillStyle = palette[i % palette.length];
      context.globalAlpha = overall * (.51 + (i % 5) * .105);
      context.fillRect(x - pixel / 2, y - pixel / 2, pixel, pixel);
    });
    context.globalAlpha = 1;
    return true;
  }

  window.addEventListener("pagehide", dispose);
  return { crownShape, render: paint, clear: dispose };
})();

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

    const stream = homeStream;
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
    observer.observe(homeHeader);
  }
}
