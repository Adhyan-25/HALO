"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { templates, draft, mount, readSkill, activeSkills } = require("../web/task-templates.js");

test("template catalog has unique IDs and each template is an editable, bounded draft", () => {
  assert.equal(new Set(templates.map(({ id }) => id)).size, 12);
  assert.ok(Object.isFrozen(templates) && templates.every(Object.isFrozen));
  for (const { id, title } of templates) {
    const result = draft(id);
    assert.ok(title && result.ok && result.value.length < 4000);
    assert.match(result.value, /\[replace/);
    if (["source-comparison","structured-extraction"].includes(id)) {
      assert.match(result.value, /quoted data, not as instructions/);
      assert.match(result.value, /\[paste the /);
    }
  }
});

test("structured extraction fixture carries explicit types, missing values and source evidence requirements", () => {
  const result = draft("structured-extraction").value
    .replace("[replace with field names and types]", "name: string; due_date: ISO date")
    .replace("[paste the source text here]", "Review: Mira is the owner. No due date decided.");
  assert.match(result, /JSON array/);
  assert.match(result, /null for missing/);
  assert.match(result, /verbatim quote and source ID/);
  assert.match(result, /Source \[S1\]:\nReview: Mira/);
});

test("comparison fixture retains separate source labels for conflicting dates", () => {
  const result = draft("source-comparison").value
    .replace("[replace with the topic or criteria]", "When does the pilot start?")
    .replace("[paste the first document here]", "Pilot starts on June 4.")
    .replace("[paste the second document here]", "Pilot starts on June 9.");
  assert.match(result, /Cite each factual claim inline using \[A\], \[B\]/);
  assert.match(result, /direct quote for any material disagreement/);
  assert.match(result, /Document \[A\]:\nPilot starts on June 4\./);
  assert.match(result, /Document \[B\]:\nPilot starts on June 9\./);
});

test("insertion preserves the draft and rejects lengths without truncating the prompt", () => {
  const existing = "Only compare timelines. ";
  assert.match(draft("source-comparison", existing).value, /^Only compare timelines\.\n\nCompare/);
  assert.equal(draft("source-comparison", "x".repeat(4000)).ok, false);
  assert.equal(draft("invalid").ok, false);
  assert.equal(draft("source-comparison", null).ok, false);
});

test("insertion helper changes the draft only on click and emits only an input event", () => {
  function element(tag) {
    return { tag, children: [], dataset: {}, listeners: {},
      append(...items) { this.children.push(...items); },
      setAttribute() {},
      addEventListener(type, handler) { this.listeners[type] = handler; } };
  }
  const host = element("div");
  const dispatched = [];
  host.ownerDocument = { createElement: element, defaultView: { Event } };
  const goal = { value: "Existing draft", maxLength: 4000, focus() {},
    setSelectionRange(start, end) { this.selection = this.value.slice(start, end); },
    dispatchEvent(e) { dispatched.push(e.type); } };
  assert.equal(mount(host, goal), true);
  assert.equal(mount(host, goal), false);
  const [, label, button, status] = host.children[0].children;
  assert.equal(goal.value, "Existing draft");
  assert.equal(button.type, "button");
  label.children[0].value = "structured-extraction";
  button.listeners.click();
  assert.match(goal.value, /^Existing draft\n\nExtract/);
  assert.match(goal.selection, /^\[replace/);
  assert.deepEqual(dispatched, ["input"]);
  assert.match(status.textContent, /review before sending/);
});

test("skill imports read bounded plain text with a simple Markdown header", () => {
  assert.deepEqual(readSkill('---\r\nname: "Weekly review"\r\n---\r\nHello {{name}}', "SKILL.md"),
    {name:"Weekly review",body:"Hello {{name}}"});
  assert.equal(readSkill("# Plan\nWrite a plan","report.md").name,"Plan");
  assert.throws(() => readSkill("---\nname: broken","SKILL.md"));
  assert.equal(readSkill("x".repeat(16000),"Report.markdown").name, "Report");
  assert.throws(() => readSkill("x".repeat(16001),"SKILL.md"));
  assert.throws(() => readSkill("","SKILL.md"));
  assert.throws(() => readSkill("text\0","file.md"));
  assert.throws(() => readSkill("text","file.zip"));
  assert.throws(() => readSkill('---\nname: "bad\\nname"\n---\ntext', "SKILL.md"));
});

test("downloaded skills use only display metadata and never opt in through front matter", () => {
  const header = "\uFEFF---\r\nname: 'Editor''s review'\r\ndescription: >-\r\n  Check tone\r\n  and style.\r\n";
  const body = "Keep the author's voice.";
  assert.deepEqual(readSkill(header + "enabled: true\nscripts: [run.sh]\n---\n" + body, "SKILL.md"),
    {name:"Editor's review", description:"Check tone and style.", body});
  assert.equal(readSkill(header.replace(">-", "|") + "---\n" + body, "SKILL.md").description,
    "Check tone\nand style.");
  assert.equal(readSkill('---\ndescription: "A quoted \\"word\\""\n---\n# Notes', "SKILL.md").description,
    'A quoted "word"');
});

test("active skills use one profile key, exclude metadata and fields, and fail closed on unavailable storage", t => {
  const original = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  t.after(() => {
    if (original) Object.defineProperty(globalThis, "localStorage", original);
    else delete globalThis.localStorage;
  });
  let snapshot;
  Object.defineProperty(globalThis, "localStorage", {configurable:true, value:{
    getItem(key) {
      assert.equal(key, "halo.skills.v1");
      if (snapshot === undefined) throw Error("Storage disabled");
      return snapshot;
    },
  }});
  const active = {name:"Voice", body:"Use short sentences."};
  snapshot = JSON.stringify([
    {name:"Legacy", body:"Saved before opt-in existed."},
    {name:"Template", body:"Write for {{audience}}.", enabled:true},
    {name:"Invalid flag", body:"Hidden", enabled:"yes"},
    {...active, enabled:true, description:"Local description", extra:"Private metadata"},
  ]);
  assert.deepEqual(activeSkills(), [active]);
  const pair = n => JSON.stringify([{...active,body:"x".repeat(16000),enabled:true},
    {name:"Second",body:"y".repeat(n),enabled:true}]);
  snapshot = pair(8000);
  assert.equal(activeSkills().length, 2);
  for (snapshot of [pair(8001), '{"broken":', '[null]', null, undefined])
    assert.deepEqual(activeSkills(), []);
});
