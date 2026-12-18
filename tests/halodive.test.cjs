const {test} = require("node:test");
const assert = require("node:assert/strict");
const h = require("../web/halodive.js");

function fixture() {
  let pending, id = 0;
  const actions = [], reviews = [];
  const frame = visible => ({visible, image:"image-" + visible, changed:true});
  const ui = {
    actions, reviews, progress() {}, stopped:()=>false,
    review: async (steps, model, revised) => {
      reviews.push({steps:steps.slice(), revised});
      return true;
    },
    async post(message) {
      if (message.prepare) {
        const steps = message.prepare.map(line => line.split("|"));
        pending = steps.slice();
        return {ticket:++id, steps};
      }
      if (message.run) {
        assert.equal(message.run, id);
        const step = pending.shift();
        actions.push(step.join("|"));
        return {completed:true, observation:frame(step[1]), next:pending.length ? ++id : null, frame:"once"};
      }
      if (message.refresh) return {observation:frame("Total 42")};
      if (message.discard) assert.equal(message.discard, id);
      pending = null;
    }
  };
  return ui;
}
const local = h.recipient({provider:"ollama",isCloud:false},"qwen3-vl:2b");

test("uses a fresh observation after each step and replaces a stale plan across apps", async () => {
  const ui = fixture(), checked = [];
  const task = h.request("Read the total in Calculator and put it in Notepad");
  assert.match(task.instructions,/inspect\|calculator/);
  assert.equal(h.request("How do I click in Chrome?"), null);
  const report = await h.execute(["inspect|calculator","type|notepad|stale"],local,async (state,image) => {
    assert.equal(image,"image-" + state.screen);
    checked.push(state.screen);
    if (state.screen === "calculator") return {decision:"wait"};
    if (state.screen === "Total 42") return h.feedback.parse({handoff:"windows",answer:"open|notepad\ntype|notepad|42"});
    if (state.remaining.length) return {decision:"continue",answer:"The editor is ready"};
    assert.equal(state.previousFinding,"The editor is ready");
    return {decision:"done",answer:"Entered 42"};
  },ui);
  assert.deepEqual(checked,["calculator","Total 42","notepad","notepad"]);
  assert.deepEqual(ui.actions,["inspect|calculator","open|notepad","type|notepad|42"]);
  assert.deepEqual(ui.reviews.map(r=>r.revised),[false,true]);
  assert.deepEqual(report,{completed:true,app:"notepad",text:"Entered 42"});
});

test("revised actions, stop during inference and repeated waits cannot dispatch extra input", async () => {
  for (const mode of ["cancel","stop","wait","error"]) {
    const ui = fixture();
    ui.review = async (_,model,revised)=>!revised;
    let checks = 0;
    const report = await h.execute(["inspect|chrome","open|word"],local,async () => {
      checks++;
      if (mode==="cancel") return {steps:["type|word|unapproved"]};
      if (mode==="stop") ui.stopped = ()=>true;
      if (mode==="error") throw Error("offline");
      return {decision:mode==="wait"?"wait":"continue",answer:"Loading"};
    },ui);
    assert.equal(report.completed,false);
    assert.equal(checks,mode==="wait"?2:1);
    assert.deepEqual(ui.actions,["inspect|chrome"]);
  }
});

test("only local vision models can receive pixels and invalid decisions stop", () => {
  assert.ok(local.vision);
  assert.equal(h.recipient({provider:"ollama",isCloud:false},"qwen3-vl:cloud").vision,false);
  assert.equal(h.recipient({provider:"openrouter",isCloud:true},"qwen3-vl:2b").vision,false);
  assert.throws(()=>h.feedback.parse({handoff:"chat",answer:"run this"}));
  assert.throws(()=>h.feedback.parse({handoff:"windows",answer:"shell|command"}));
});
