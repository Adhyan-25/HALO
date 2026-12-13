(() => {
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
  let trip;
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

  function stop() {
    if (!trip) return;
    const old = trip;
    trip = null;
    cancelAnimationFrame(old.frame);
    dispose();
    old.finish?.();
  }

  function play({ from, to, duration = 960, onProgress, finish }) {
    if (!enabled() || !from || !to) return false;
    stop();
    if (!ensureCanvas()) return false;
    const current = { frame: 0, finish };
    trip = current;
    const start = performance.now();
    function frame(now) {
      if (trip !== current) return;
      const progress = clamp((now - start) / duration);
      if (progress >= 1 || !enabled() || document.hidden) { stop(); return; }
      paint({ from, to, progress });
      onProgress?.(progress);
      current.frame = requestAnimationFrame(frame);
    }
    current.frame = requestAnimationFrame(frame);
    return true;
  }

  window.haloParticleStream = {
    play,
    crownShape,
    render(state) { return !trip && paint(state); },
    clear() { if (!trip) dispose(); },
    get playing() { return Boolean(trip); },
  };

  function syncMotion() {
    if (enabled()) return;
    stop();
    dispose();
  }
  reduced.addEventListener?.("change", syncMotion);
  contrast.addEventListener?.("change", syncMotion);
  window.addEventListener("pagehide", () => { stop(); dispose(); });
  document.addEventListener("visibilitychange", () => { if (document.hidden) { stop(); dispose(); } });

  // A solely decorative, one-shot arrival marker. Never cancel or delay a link.
  // File-based help and blocked storage simply omit the cross-document effect.
  if (!/^https?:$/.test(location.protocol)) return;
  const key = "halo-particle-arrival";
  const canonicalPath = (url) => url.pathname.replace(/\/index\.html$/i, "/").replace(/\/$/, "") || "/";
  const box = (element) => {
    if (!element) return null;
    const style = getComputedStyle(element);
    if (style.visibility !== "visible" || Number(style.opacity) < .08) return null;
    const { left, top, width, height } = element.getBoundingClientRect();
    if (!width || !height || top + height < 0 || top > innerHeight) return null;
    return { left, top, width, height };
  };
  const brand = () => document.querySelector(".halo-nav-brand");
  function crown(element) {
    const rect = box(element);
    if (!rect) return null;
    const width = Math.min(42, rect.width);
    return { left: rect.left + (rect.width - width) / 2, top: rect.top, width, height: Math.min(18, rect.height) };
  }

  window.addEventListener("click", (event) => {
    if (!enabled() || !event.isTrusted || event.defaultPrevented || event.button !== 0 ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target?.closest?.("a[href]");
    if (!link?.closest(".halo-header, .effort-bar, #workbench-menu") ||
        link.hasAttribute("download") || (link.target && link.target !== "_self")) return;
    const target = new URL(link.href);
    if (target.origin !== location.origin || target.pathname === location.pathname) return;
    const homeHalo = document.querySelector("#home-travelling-halo");
    const from = homeHalo && homeHalo.dataset.position !== "navbar"
      ? box(homeHalo) : (crown(brand()) || crown(link));
    if (!from) return;
    try {
      sessionStorage.setItem(key, JSON.stringify({ path: canonicalPath(target), from, at: Date.now() }));
    } catch { /* Storage denial is a normal static fallback. */ }
  }, { passive: true });

  const root = document.documentElement;
  let pending;
  try {
    pending = JSON.parse(sessionStorage.getItem(key));
    if (pending) sessionStorage.removeItem(key);
  } catch { /* Storage denial is a normal static fallback. */ }
  const type = performance.getEntriesByType?.("navigation")?.[0]?.type;
  const valid = enabled() && pending && type !== "reload" && type !== "back_forward" &&
    pending.path === canonicalPath(location) && Date.now() - pending.at <= 2600 &&
    ["left", "top", "width", "height"].every((part) => Number.isFinite(pending.from?.[part]));

  // Arm before the body can paint. An unsupported canvas never masks the mark.
  if (!valid || !document.createElement("canvas").getContext?.("2d")) return;
  root.setAttribute("data-halo-arrival-pending", "");
  const clearPending = () => root.removeAttribute("data-halo-arrival-pending");
  const fallback = window.setTimeout(clearPending, 2600);

  function arrive() {
    clearTimeout(fallback);
    const armed = root.hasAttribute("data-halo-arrival-pending");
    clearPending();
    if (!armed || !enabled()) return;

    const mark = document.querySelector("#home-travelling-halo, .welcome img[src$='classic-halo-logo.svg'], .account-orbit");
    const actual = box(mark);
    const target = actual ? mark : brand();
    const to = actual || crown(target);
    if (!target || !to) return;
    const className = actual ? "halo-stream-landing-mark" : "halo-stream-landing-crown";
    const finish = () => {
      target.classList.remove(className);
      target.style.removeProperty("--halo-arrival-ink");
    };
    if (play({ from: pending.from, to, finish,
      onProgress: (p) => target.style.setProperty("--halo-arrival-ink", ease(clamp((p - dockStart) / (1 - dockStart)))),
    })) target.classList.add(className);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", arrive, { once: true });
  else requestAnimationFrame(arrive);
})();
