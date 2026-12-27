const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const test = require("node:test");

// Exercise the production projector and DOM mutations without a provider or browser timing.
const script = fs.readFileSync(path.join(__dirname, "../web/app.js"), "utf8");
const start = script.indexOf("// Preview just the user-facing string");
const end = script.indexOf("async function readRelayEvents", start);
assert.ok(start >= 0 && end > start);
const fixture = new vm.Script(script.slice(start, end) + "\nthis.preview = streamedAnswerPreview();");

function workbench() {
  let nextFrame = 0, attached = null;
  const frames = new Map();
  const work = { parsed: 0, written: 0 };
  function element(tag) {
    let value = "";
    return {
      tag, children: [], isConnected: false, style: {},
      setAttribute() {},
      append(child) { this.children.push(child); },
      remove() { this.isConnected = false; if (this === attached) attached = null; },
      get lastElementChild() { return this.children.at(-1); },
      get textContent() { return this.children.length ? this.children.map(node => node.textContent).join("") : value; },
      set textContent(text) { this.children.length = 0; value = text; work.written += text.length; },
    };
  }
  const env = vm.createContext({
    performance: { now: () => nextFrame },
    element,
    trace: { append(box) { attached = box; box.isConnected = true; } },
    document: { createTextNode(text) { work.written += text.length; return {
      textContent: text, appendData(extra) { this.textContent += extra; work.written += extra.length; },
    }; } },
    requestAnimationFrame(fn) { const id = ++nextFrame; frames.set(id, fn); return id; },
    cancelAnimationFrame(id) { frames.delete(id); },
    viewingSavedTrace: false, activePrompt: {}, busy: true, followingOutput: false,
    updateConversationFollow() {},
    JSON: { parse(text) { work.parsed += text.length; return JSON.parse(text); } },
  });
  fixture.runInContext(env);
  return {
    preview: env.preview, work, env,
    frame() { const pending = [...frames.values()]; frames.clear(); pending.forEach(fn => fn()); },
    content() { return attached?.lastElementChild; },
    detach() { attached?.remove(); },
  };
}

test("structured partials preserve split escapes and keep handoffs private", () => {
  const w = workbench();
  const feed = w.preview.start(false);
  const frames = [
    [' ```js', ''], ['on\n{"handoff":"private', ''], [' draft","answer":"A', 'A'],
    ['\\', 'A'], ['nB\\uD8', 'A\nB'], ['3D', 'A\nB'], ['\\uDE', 'A\nB'],
    ['00 and \\', 'A\nB😀 and '], ['"quoted\\"', 'A\nB😀 and "quoted"'],
    ['","internal":"never preview this"}', 'A\nB😀 and "quoted"'],
  ];
  for (const [fragment, expected] of frames) {
    feed(fragment);
    w.frame();
    assert.equal(w.content()?.textContent ?? "", expected);
    assert.equal(w.preview.firstShownAt(), expected ? 3 : null);
  }
  assert.equal(w.preview.snapshot(), 'A\nB😀 and "quoted"');
  assert.equal(w.preview.received(), true);
});

test("hidden previews catch up, a detached preview rebuilds, and stop sees pending text", () => {
  const w = workbench();
  const feed = w.preview.start(false);
  feed('{"answer":"First');
  w.frame();
  w.env.viewingSavedTrace = true;
  w.detach();
  feed(' second');
  w.frame();
  assert.equal(w.content(), undefined);
  w.env.viewingSavedTrace = false;
  feed(' third');
  w.frame();
  assert.equal(w.content()?.textContent, "First second third");
  feed(' after frame');
  assert.equal(w.preview.snapshot(), "First second third after frame");
  w.preview.clear();
  w.frame();
  assert.equal(w.content(), undefined);
  assert.equal(w.preview.received(), false);
});

test("invalid stream text does not expose content after a malformed literal", () => {
  for (const bad of ["\t secret", "\\q secret"]) {
    const w = workbench();
    const feed = w.preview.start(false);
    feed('{"answer":"safe');
    w.frame();
    feed(bad);
    w.frame();
    feed(' and more","handoff":"private"}');
    w.frame();
    assert.equal(w.content()?.textContent, "safe");
    assert.equal(w.preview.snapshot(), "safe");
  }
});

test("structured preview parses and writes only the newly painted text", () => {
  const w = workbench();
  const feed = w.preview.start(false);
  const fragment = "abc \\u263a ".repeat(10);
  const decoded = "abc ☺ ".repeat(10);
  let first;
  feed('{"answer":"');
  for (let i = 1; i <= 128; i++) {
    feed(fragment);
    w.frame();
    const current = w.content();
    first ??= current.children[0];
    assert.equal(current.textContent, decoded.repeat(i));
    assert.equal(current.children[0], first, "mounted preview text node must remain stable");
  }
  assert.deepEqual(w.work, {parsed: (fragment.length + 2) * 128, written: decoded.length * 128});
  assert.ok(first, "preview uses a stable text node");
});

test("retired callbacks cannot extend the next preview after a stage change", () => {
  const w = workbench();
  const stale = w.preview.start(false);
  stale('{"answer":"old');
  const current = w.preview.start(true);
  current("direct");
  stale(" not current");
  w.frame();
  assert.equal(w.content()?.textContent, "direct");
  assert.equal(w.preview.snapshot(), "direct");
});
