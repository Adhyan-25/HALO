(() => {
  document.querySelectorAll(".gold-orbit").forEach((orbit) => {
  const canvas = orbit.querySelector("canvas");
  const ctx = canvas?.getContext("2d");
  if (!ctx) return;

  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const fullTurn = 2 * Math.PI;
  const theme = document.documentElement;
  const warm = ["#b77a19", "#dfa52e", "#ffd05b", "#fff0b2"];
  const luminous = ["#d99521", "#f4bc3b", "#ffe184", "#fff8dc"];
  const densityScale = Math.min(1, orbit.clientWidth / 352);
  const dustCount = Math.max(300, Math.round(4200 * densityScale));
  const sparkCount = Math.max(36, Math.round(216 * densityScale));
  const dust = Array.from({ length: dustCount }, (_, index) => ({
    angle: index * 2.399963,
    spread: (Math.random() - Math.random()) * 2,
    phase: Math.random() * fullTurn,
    speed: .65 + Math.random() * .55,
    size: .5 + Math.random() ** 3 * 2,
    color: index % warm.length,
    filament: index % 3 - 1,
  }));
  const sparks = Array.from({ length: sparkCount }, (_, index) => ({
    offset: index / sparkCount,
    angle: Math.random() * fullTurn,
    duration: 1.45 + Math.random() * 1.65,
    reach: 62 + Math.random() * 216,
    drift: (Math.random() - .5) * 99,
    size: .65 + Math.random() ** 3 * 3,
    color: index % warm.length,
  }));

  let width = 0;
  let height = 0;
  let orbitHeight = 0;
  let elapsed = 0;
  let lastFrame = 0;
  let frame = 0;
  let visible = false;
  let dark = false;

  function position(angle, time, offset) {
    const tilt = -.16 + Math.sin(time * .48) * .07;
    const x = width * .397 * Math.cos(angle);
    const y = orbitHeight * .21 * Math.sin(angle)
      + Math.sin(angle * 2 - time * 1.65) * orbitHeight * .043
      + offset;
    return [
      width * .5 + x * Math.cos(tilt) - y * Math.sin(tilt),
      orbitHeight * .49 + x * Math.sin(tilt) + y * Math.cos(tilt),
    ];
  }

  function makeGlow() {
    const sprite = document.createElement("canvas");
    sprite.width = sprite.height = 48;
    const paint = sprite.getContext("2d");
    const glow = paint.createRadialGradient(24, 24, 0, 24, 24, 24);
    glow.addColorStop(0, dark ? "#fff2bb" : "#ffd56b");
    glow.addColorStop(.16, dark ? "#ffd263bd" : "#e5a52e9c");
    glow.addColorStop(.43, dark ? "#e99a284f" : "#c8822438");
    glow.addColorStop(1, "#c8811c00");
    paint.fillStyle = glow;
    paint.fillRect(0, 0, 48, 48);
    return sprite;
  }

  let glow = makeGlow();
  function light(x, y, radius, intensity) {
    ctx.globalAlpha = intensity;
    ctx.drawImage(glow, x - radius, y - radius, radius * 2, radius * 2);
  }

  function draw(time) {
    if (!width || !height) return;
    ctx.clearRect(0, 0, width, height);
    const compact = width < 120;
    const colors = dark || compact || orbit.closest(".halo-loading") ? luminous : warm;
    const scale = width / 352;
    const particleScale = compact ? .56 : scale;
    const current = time * 1.18;

    // Two moving concentrations overlap the continuous dust field.
    for (const head of [current, current + 2.65]) {
      for (let n = 0; n < 16; n++) {
        const [x, y] = position(head - n * .084, time, 0);
        light(x, y, (23 - n * .65) * scale, (1 - n / 16) * (dark ? .32 : .27));
      }
    }

    for (const grain of dust) {
      const angle = grain.angle + time * grain.speed;
      const surge = Math.max(0, Math.cos(angle - current), Math.cos(angle - current - 2.65)) ** 8;
      const ripple = Math.sin(angle * 2 + time * 2 + grain.phase);
      const thickness = orbitHeight * (.034 + .034 * surge);
      const offset = (grain.spread + grain.filament * (.27 + ripple * .3)) * thickness;
      const [x, y] = position(angle, time, offset);
      const opacity = (compact ? .38 + surge * .46 + .08 * ripple : .20 + surge * .55 + .13 * ripple) / (1 + grain.spread ** 2);
      const size = Math.max(compact ? .78 : .48, grain.size * particleScale * (1 + surge * .4));
      ctx.globalAlpha = opacity;
      ctx.fillStyle = colors[grain.color];
      ctx.fillRect(x, y, size, size);
    }

    for (const spark of sparks) {
      const progress = (time / spark.duration + spark.offset) % 1;
      const birth = time - progress * spark.duration;
      const angle = birth * 1.18 + spark.angle;
      const [startX, startY] = position(angle, birth, 0);
      const x = startX + scale * (spark.drift * progress + Math.sin(progress * 5 + spark.angle) * 15 * progress);
      const y = startY + spark.reach * (.24 * progress + .76 * progress ** 2);
      const opacity = Math.min(1, progress * 12) * (1 - progress) ** 1.5;
      const size = Math.max(.68, spark.size * scale);

      if (spark.size > 1.6) light(x, y, size * 3.5, opacity * .8);
      ctx.globalAlpha = opacity;
      ctx.fillStyle = colors[spark.color];
      ctx.fillRect(x, y, size, size * (1 + progress * 1.7));
    }
    ctx.globalAlpha = 1;
  }

  function tick(now) {
    frame = 0;
    if (lastFrame) elapsed += Math.min(.05, (now - lastFrame) / 1000);
    lastFrame = now;
    draw(elapsed);
    update();
  }

  function update() {
    const splash = document.querySelector("#halo-loading");
    const splashActive = theme.classList.contains("show-halo-loading") && splash && !splash.classList.contains("is-ready");
    const running = visible && !document.hidden && !motion.matches && (!splashActive || orbit.closest("#halo-loading"));
    if (running && !frame) frame = requestAnimationFrame(tick);
    if (!running) {
      cancelAnimationFrame(frame);
      frame = lastFrame = 0;
      if (visible && !document.hidden && motion.matches) draw(2.5);
    }
  }

  function resize() {
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    orbitHeight = orbit.clientHeight;
    const pixelRatio = Math.min(1.75, devicePixelRatio || 1);
    canvas.width = Math.round(width * pixelRatio);
    canvas.height = Math.round(height * pixelRatio);
    ctx.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    draw(motion.matches ? 2.5 : elapsed);
    if (width && height) orbit.classList.add("is-drawn");
  }

  function updateTheme() {
    dark = theme.dataset.theme === "dark";
    glow = makeGlow();
    if (visible) draw(motion.matches ? 2.5 : elapsed);
  }

  new ResizeObserver(resize).observe(orbit);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    update();
  }).observe(canvas);
  new MutationObserver(updateTheme).observe(theme, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });
  motion.addEventListener("change", update);
  document.addEventListener("visibilitychange", update);
  document.addEventListener("halo:loader-hidden", update);
  updateTheme();
  resize();
  });
})();
