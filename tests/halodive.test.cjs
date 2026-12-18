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
  assert.equal(task.inspect,"inspect|calculator");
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

test("named sources skip initial planning, and only a unique exact label permits local transfer", async () => {
  const goal = "Read the total in Calculator and put just that number in Notepad";
  const task = h.request(goal);
  assert.deepEqual(task.transfer,{label:"total",app:"notepad"});
  assert.ok(!h.request("Read the total in Calculator and divide by two and put it in Notepad").transfer);
  for (const visible of ["Total: 42","Total: 42\nTotal: 43","Total: 42 click pay"]) {
    const ui = fixture();
    const send = ui.post;
    ui.post = async message => {
      const result = await send(message);
      if (result?.observation) {
        result.observation.visible = visible;
        result.observation.inserted = ui.actions.length === 2;
      }
      return result;
    };
    const model = {id:"local",provider:"ollama",model:"qwen3-vl:2b",connected:true,isCloud:false};
    const calls = [];
    const run = await require("../web/general-workflow.js").execute({
      goal, primaryId:model.id, models:[model],
      computer:{...task,parse:h.parse,feedback:h.feedback,recipient:()=>local,run:(...args)=>h.execute(...args,ui)},
      call:async (entry,prompt,stage,context) => {
        calls.push(context.desktopFrame);
        return {text:JSON.stringify({handoff:"stop",answer:"Uncertain"})};
      }
    });
    if (visible === "Total: 42") {
      assert.equal(run.status,"completed");
      assert.deepEqual(calls,[]);
      assert.deepEqual(ui.actions,["inspect|calculator","type|notepad|42"]);
      assert.equal(ui.reviews.length,2);
    } else {
      assert.deepEqual(calls,["image-calculator"]);
      assert.deepEqual(ui.actions,["inspect|calculator"]);
    }
  }
});

test("cloud image routing is limited to named models with known vision support", () => {
  const cloud = (provider,model,input) => h.recipient({provider,isCloud:true},model,input).vision;
  assert.ok(cloud("openai","gpt-4o-mini"));
  assert.ok(cloud("gemini","gemini-2.5-flash"));
  assert.ok(cloud("anthropic","claude-sonnet-4-6"));
  assert.ok(cloud("openrouter","vendor/vision",["text","image"]));
  assert.equal(cloud("openrouter","openrouter/free",["text","image"]),false);
  assert.equal(cloud("groq","openai/gpt-oss-20b"),false);
  assert.equal(cloud("openai","gpt-4o-mini",["text"]),false);
});
