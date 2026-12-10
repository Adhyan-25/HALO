const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname, "../web/app.js"), "utf8");
const start = source.indexOf("const GEMINI_WORKBENCH_VISION");
const end = source.indexOf("async function runExecution", start);
assert(start >= 0 && end > start);

function fixture({selected = "vision", strict = false, allow = true, privacy = "hybrid", cost = "", budget = 5000} = {}) {
  const file = {size:64, type:"image/png"};
  let attachment = {file};
  const notices = [], calls = [], consent = [], answers = [];
  const entries = [{id:"vision",provider:"gemini",label:"Gemini 2.5 Flash",model:"gemini-2.5-flash"},
    {id:"unsupported",provider:"gemini",label:"Other",model:"gemini-2.5-pro"}];
  const element = () => ({setAttribute(){}, after(){}, replaceChildren(){}, removeAttribute(){},scrollIntoView(){}});
  const context = {
    configuredComposerModels: () => entries, resolvedModelName: m => m.model,
    getWorkbenchImageAttachment: () => attachment,
    composerPinnedId:selected, workbenchDocument:null, pendingPromptEdit:null,
    clearWorkbenchImageAttachment: () => { attachment = null; },
    setWorkbenchAttachmentStatus: m => notices.push(m), showNotice: () => {},
    routingPrefs: {get: () => ({privacy})}, strictZeroCostControl:{checked:strict},
    HaloRoutingPreferences:{routeBlock: () => null},
    form:{elements:{goal:{value:"What is visible?"},budget:{valueAsNumber:budget}}},
    document:{querySelector(selector){ return selector === "#cost-limit" ? {value:cost} : element(); }},
    busy:false, runButton:element(), updateChatModeControls(){}, renderChatSidebar(){}, resizeInputs(){}, element,
    window:{confirm:m => { consent.push(m); return allow; }},
    createImageBitmap:async () => ({width:384,height:384,close(){}}), TextEncoder,
    FileReader:class {
      readAsDataURL(){ this.result = "data:image/png;base64,ZmFrZQ=="; this.onload(); }
    },
    renderAssistantMarkdown:(_, answer) => answers.push(answer),
    callModelStage: async (...args) => {
      calls.push(args);
      return {text:'{"answer":"A fixture."}'};
    },
  };
  vm.createContext(context);
  vm.runInContext(source.slice(start,end)+"\nthis.send = runWorkbenchImage;", context);
  return {send: compare => context.send(attachment, compare), notices, calls, consent, answers, context};
}

test("image Send requires consent and passes only the question and image to selected Gemini", async () => {
  const f = fixture();
  await f.send(false);
  assert.equal(f.calls.length,1);
  assert.match(f.consent[0], /metadata.*Google Gemini.*no|metadata.*Google Gemini.*not save/i);
  const call = f.calls[0];
  assert.equal(call[0].id,"vision");
  assert.match(call[1], /only what is visible.*missing or illegible.*Question:\nWhat is visible\?/);
  assert.equal(call[2],"solve");
  assert.deepEqual(JSON.parse(JSON.stringify(call[3])), {image:{mime_type:"image/png",data:"ZmFrZQ=="}});
  assert.equal(call[8],undefined);
  assert.equal(call[9],true); // Explicitly disables learning/evidence side effects.
  assert.deepEqual(f.answers,["A fixture."]);
  assert.equal(f.context.getWorkbenchImageAttachment(),null);
  assert.equal(f.context.form.elements.goal.value,"");
});

test("unknown model, declined send, strict/local-only, comparison and bounds never go text-only", async () => {
  for (const [options, compare, rejection] of [
    [{selected:"unsupported"}, false, /Select Gemini.*No image or text/],
    [{selected:null}, false, /Select Gemini.*No image or text/],
    [{allow:false},false,/canceled/],
    [{strict:true},false,/Strict Zero Cost/],
    [{privacy:"local-only"},false,/local-only/],
    [{cost:"0.001"},false,/cost ceiling/],
    [{budget:100},false,/token allowance/],
    [{},true,/comparison/],
  ]) {
    const f = fixture(options);
    await f.send(compare);
    assert.equal(f.calls.length,0);
    assert.match(f.notices.at(-1),rejection);
    assert(f.context.getWorkbenchImageAttachment());
  }
});
