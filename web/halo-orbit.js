(() => {
  if (!window.ResizeObserver || !window.IntersectionObserver) return;
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const theme = document.documentElement;
  const turn = 2 * Math.PI;

  // A toroidal ribbon. Each sample carries the centre of the band and the
  // projected radial and vertical axes for all the silk filaments at that point.
  function mount(orbit) {
    const canvas = orbit.querySelector("canvas");
    const ctx = canvas?.getContext("2d");
    if (!ctx) return;
    const small = orbit.classList.contains("account-orbit");
    const steps = small ? 56 : 144;
    const track = Array.from({length: steps + 1}, (_, i) => {
      const angle = i * turn / steps;
      return {angle, cos: Math.cos(angle), sin: Math.sin(angle)};
    });
    let time = 0, last = 0, frame = 0, visible = false;
    const dark = () => theme.dataset.theme === "dark";

    function project() {
      const tilt = -.145 + .034 * Math.sin(time * .65);
      const pitch = .245 + .028 * Math.sin(time * .72);
      const c = Math.cos(tilt), s = Math.sin(tilt);
      for (const p of track) {
        const phase = p.angle * 3 - time * 1.05;
        const wave = Math.sin(p.angle * 2 + time * .72);
        const scale = 1 / (1 - .1 * p.sin);
        const x = p.cos * 169;
        const y = pitch * p.sin * 169 + 2.8 * wave;
        p.x = 220 + (c * x - s * y) * scale;
        p.y = 78 + (s * x + c * y) * scale;
        // Rotate the ribbon about its tangent as the wave travels around it.
        const radial = 12 * Math.sin(phase);
        const vertical = radial * pitch * p.sin + 9 * Math.cos(phase);
        p.dx = (c * radial * p.cos - s * vertical) * scale;
        p.dy = (s * radial * p.cos + c * vertical) * scale;
        p.curl = 4 * Math.cos(phase + wave);
      }
    }

    function glint(p, size) {
      const glow = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, size * 2);
      glow.addColorStop(0, "#fffef0");
      glow.addColorStop(.12, "#fff2bcde");
      glow.addColorStop(.42, "#ffb63450");
      glow.addColorStop(1, "#ffc25100");
      ctx.fillStyle = glow;
      ctx.fillRect(p.x - 2*size, p.y - 2*size, 4*size, 4*size);
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(.13);
      ctx.scale(size * .65, size);
      ctx.beginPath();
      ctx.moveTo(0, -1);
      for (let i = 0; i < 4; i++) {
        ctx.quadraticCurveTo(.045, -.045, 1, 0);
        ctx.rotate(Math.PI / 2);
      }
      ctx.fillStyle = "#fffffa";
      ctx.fill();
      ctx.restore();
    }

    function draw() {
      const night = dark();
      ctx.clearRect(0, 0, 440, 166);
      project();
      const gold = ctx.createLinearGradient(45, 0, 395, 0);
      const colors = night
        ? ["#d88624","#ffefac","#ed9d32","#fffddf","#ffc954","#ffedb9","#e99738","#fffddc","#ffb43e"]
        : ["#ac520d","#ffcf64","#b7600a","#f7ab2a","#ffdc83","#e68d15","#a94d0a","#ffd062","#b55209"];
      colors.forEach((color, i) => gold.addColorStop(i / (colors.length - 1), color));

      function thread(start, offset, color, thickness, opacity) {
        ctx.beginPath();
        for (let i = start; i <= start + steps / 2; i++) {
          const p = track[i];
          ctx.lineTo(p.x + offset * p.dx, p.y + offset * p.dy + p.curl * offset * offset);
        }
        ctx.strokeStyle = color;
        ctx.lineWidth = thickness;
        ctx.globalAlpha = opacity;
        ctx.stroke();
      }
      // Draw the far arc first. Thin, translucent gold leaf around a white core.
      for (const start of [steps / 2, 0]) {
        const light = start === 0 ? 1 : .73;
        if (!small) {
          for (const width of [40, 26, 14, 8]) thread(start, 0, "#ffb42d", width, 1.25 / width);
          thread(start, -1.48, gold, .75, .42);
          thread(start, 1.38, gold, .6, .44);
        }
        const count = small ? 4 : 18;
        for (let i = -count; i <= count; i++) {
          const lane = i / count;
          thread(start, lane, gold, small ? 2.2 : .82, light * (.27 + .24 * Math.cos(i * 2.3)));
        }
        thread(start, -.27, gold, small ? 6 : 3.6, light);
        thread(start, .45, gold, 1.4, light * .85);
        thread(start, -.26, "#fff7c9", 1.45, light);
        thread(start, .22, "#fffefa", .9, light);
      }
      if (!small) {
        // Stable seeds keep the same flecks in light and dark mode.
        ctx.fillStyle = night ? "#ffdf94" : "#ce770d";
        for (let i = 0; i < 200; i++) {
          const phase = i * 2.39996 + time * .22;
          const index = (phase % turn) / turn * steps;
          const p = track[Math.floor(index)], next = track[Math.floor(index) + 1];
          const f = index % 1;
          const radius = 5 + 33 * (.5 + .5 * Math.sin(i * 7.39)) ** 3;
          const a = i * 47 + .4 * time;
          ctx.globalAlpha = (.42 + .25 * Math.cos(i * 4 + time)) * (1 - radius / 48);
          ctx.beginPath();
          ctx.arc(p.x + (next.x - p.x) * f + radius * Math.cos(a),
            p.y + (next.y - p.y) * f + .77 * radius * Math.sin(a),
            .38 + .75 * Math.cos(i * 13.67) ** 4, 0, turn);
          ctx.fill();
        }
        ctx.globalAlpha = 1;
        for (const [i, size] of [[11, 10], [51, 16], [84, 7], [128, 13]]) {
          glint(track[i], size * (.82 + .25 * Math.sin(i + time * 1.7)));
        }
      }
      ctx.globalAlpha = 1;
    }

    function tick(now) {
      if (!last || now - last >= 30) {
        if (last) time += Math.min(.05, (now - last) / 1000);
        last = now;
        draw();
      }
      frame = requestAnimationFrame(tick);
    }
    function update() {
      const run = visible && orbit.isConnected && orbit.dataset.docked !== "true" &&
        !document.hidden && !motion.matches;
      if (run && !frame) frame = requestAnimationFrame(tick);
      if (!run) {
        cancelAnimationFrame(frame);
        frame = last = 0;
      }
    }
    function resize() {
      if (!orbit.clientWidth || !orbit.clientHeight) return;
      const ratio = Math.min(devicePixelRatio || 1, 2);
      canvas.width = Math.round(orbit.clientWidth * ratio);
      canvas.height = Math.round(orbit.clientHeight * ratio);
      ctx.setTransform(canvas.width / 440, 0, 0, canvas.height / 166, 0, 0);
      draw();
      orbit.classList.add("is-drawn");
    }
    new ResizeObserver(resize).observe(orbit);
    new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      update();
    }).observe(orbit);
    orbit.addEventListener("halo:dock-change", update);
    motion.addEventListener("change", update);
    document.addEventListener("visibilitychange", update);
    resize();
  }
  document.querySelectorAll(".gold-orbit").forEach(mount);
})();
