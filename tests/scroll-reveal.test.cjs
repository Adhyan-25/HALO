const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const script = fs.readFileSync(path.join(__dirname, "../web/scroll-reveal.js"), "utf8");

function setup(matches = false) {
  let onIntersect, onMotionChange;
  const stopped = new Set();
  const createTarget = (replay = false) => {
    const classes = new Set(["reveal"]);
    return {
      classList: {
        contains: name => classes.has(name),
        add: name => classes.add(name),
        remove: (...names) => names.forEach(name => classes.delete(name)),
        toggle: (name, active) => active ? classes.add(name) : classes.delete(name),
      },
      hasAttribute: name => name === "data-reveal-repeat" && replay,
      style: { setProperty() {}, removeProperty() {} },
    };
  };
  const tv = createTarget(true);
  const text = createTarget();
  const document = {
    documentElement: createTarget(),
    querySelectorAll: () => [tv, text],
    querySelector: () => null,
  };
  class IntersectionObserver {
    constructor(callback) { onIntersect = callback; }
    observe() {}
    unobserve(target) { stopped.add(target); }
    disconnect() {}
  }
  vm.runInNewContext(script, {
    document,
    window: {
      IntersectionObserver,
      matchMedia: () => ({ matches, addEventListener: (_, cb) => { onMotionChange = cb; } }),
    },
    IntersectionObserver,
  });
  return {
    tv, text, document, stopped,
    update: (target, isIntersecting) => onIntersect([{ target, isIntersecting }]),
    reduce: () => onMotionChange({ matches: true }),
  };
}

const visible = target => target.classList.contains("halo-scroll-visible");

test("the TV reveals again after leaving, while ordinary content reveals only once", () => {
  const { tv, text, stopped, update } = setup();
  assert.equal(visible(tv), false);
  update(tv, true);
  assert.equal(visible(tv), true);
  assert.equal(stopped.has(tv), false);
  update(tv, false);
  assert.equal(visible(tv), false);
  update(tv, true);
  assert.equal(visible(tv), true);
  update(text, true);
  assert.equal(stopped.has(text), true);
});

test("reduced motion leaves content unhidden, including when enabled mid-session", () => {
  const { tv, document, reduce } = setup();
  reduce();
  assert.equal(tv.classList.contains("halo-scroll-reveal"), false);
  assert.equal(document.documentElement.classList.contains("halo-motion-enabled"), false);
  assert.equal(setup(true).tv.classList.contains("halo-scroll-reveal"), false);
});
