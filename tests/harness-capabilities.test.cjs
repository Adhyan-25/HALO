"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { normalizeSnapshot } = require("../web/model-catalogue.js");
const { assessCompatibility, checkStructuredAnswer, runFixture } = require("../web/harness-capabilities.js");

const provider = "openrouter";
const model = "fixture/model";
const text = '{"answer":"The sample is blue.","handoff":"Sample color: blue."}';
const makeRecord = parameters => normalizeSnapshot({ data: [{
  id: model,
  architecture: { input_modalities: ["text"], output_modalities: ["text"] },
  supported_parameters: parameters,
}] })[0];
const selection = { provider, model, configured: true };

test("standalone assessment does not pretend a model is selected, configured or tested", () => {
  assert.deepEqual(assessCompatibility(), {
    connection: "no-selection", declaration: "unknown", contract: "not-tested",
  });
  assert.equal(assessCompatibility({selection:{...selection, configured:false}}).connection, "not-configured");
  assert.equal(assessCompatibility({selection:{provider, model}}).connection, "unknown");
});

test("fresh matching normalized catalogue capabilities are provider declarations, not observations", () => {
  const record = makeRecord(["response_format","structured_outputs"]);
  assert.deepEqual(assessCompatibility({selection, catalogue:{status:"fresh",record}}), {
    connection: "configured", declaration: "provider-declared", contract: "not-tested",
  });
  assert.equal(assessCompatibility({selection, catalogue:{status:"stale",record}}).declaration,"unknown");
  assert.equal(assessCompatibility({selection:{...selection,model:"other/model"},catalogue:{status:"fresh",record}}).declaration,"unknown");
  assert.equal(assessCompatibility({selection,catalogue:{status:"fresh",record:makeRecord(["response_format"])}}).declaration,"format-only");
  assert.equal(assessCompatibility({selection,catalogue:{status:"fresh",record:makeRecord([])}}).declaration,"unknown");
});

test("applies the existing answer/handoff contract without including raw content in evidence", () => {
  assert.deepEqual(checkStructuredAnswer(text), {state:"passed", issue:null});
  assert.deepEqual(checkStructuredAnswer('{"answer":"A"}'),{state:"failed",issue:"answer-or-handoff"});
  assert.deepEqual(checkStructuredAnswer('plain text'),{state:"failed",issue:"json"});
  assert.deepEqual(checkStructuredAnswer('x'.repeat(65000)),{state:"failed",issue:"response-size"});
  assert.deepEqual(checkStructuredAnswer('{"answer":"A","handoff":"B","extra":"never in evidence"}'),{state:"passed",issue:null});
});

test("only trusted, matching observed responses affect the contract; fixtures and aliases do not", () => {
  const observation = {kind:"provider-response", provider, model, response:text};
  assert.equal(assessCompatibility({selection, observation}).contract,"passed");
  assert.equal(assessCompatibility({selection, observation:{...observation,response:"invalid"}}).contract,"failed");
  assert.equal(assessCompatibility({selection:{...selection,configured:false}, observation}).contract,"not-tested");
  assert.equal(assessCompatibility({selection, observation:{...observation,model:"another/model"}}).contract,"not-tested");
  assert.equal(assessCompatibility({selection, observation:{...observation,kind:"fixture"}}).contract,"not-tested");
  const alias={...selection,model:"openrouter/free"};
  assert.equal(assessCompatibility({selection:alias,observation:{...observation,model:alias.model}}).contract,"not-tested");
  assert.equal(assessCompatibility({selection:{...selection,version:"artifact-1"}, observation}).contract,"not-tested");
  assert.equal(assessCompatibility({selection:{...selection,version:"artifact-1"}, observation:{...observation,version:"artifact-1"}}).contract,"passed");
});

test("the built-in fixtures are deterministic, and an unknown fixture never runs", () => {
  assert.deepEqual(runFixture("valid"),{state:"passed",issue:null});
  assert.deepEqual(runFixture("missing-handoff"),{state:"failed",issue:"answer-or-handoff"});
  assert.deepEqual(runFixture("not-json"),{state:"failed",issue:"json"});
  assert.equal(runFixture("https://not-an-allowed-fixture.invalid"),null);
});

test("recent Workbench evidence contains only a verdict, exact identity and observation time", () => {
  const { recordWorkbenchAnswer, recentWorkbenchContract } = require("../web/harness-capabilities.js");
  const now = 1_800_000_000_000;
  const input = { selection, returnedModel: model, stage: "solve", response: text, at: now };
  const item = recordWorkbenchAnswer(input);
  assert.deepEqual(item, { kind: "workbench-contract", provider, model, state: "passed", at: now });
  assert.equal(recentWorkbenchContract(selection, item, now), "passed");
  assert.equal(recentWorkbenchContract(selection, item, now + 900_001), "not-tested");
  assert.equal(recentWorkbenchContract(selection, item, now - 1), "not-tested");
  assert.equal(recentWorkbenchContract({...selection, configured:false}, item, now), "not-tested");
  assert.equal(recentWorkbenchContract({...selection, model:"another/model"}, item, now), "not-tested");
  assert.equal(recentWorkbenchContract(selection, {...item, state:"fixture"}, now), "not-tested");
  assert.equal(recordWorkbenchAnswer({...input, stage:"assess"}), null);
  assert.equal(recordWorkbenchAnswer({...input, returnedModel:undefined}), null);
  assert.equal(recordWorkbenchAnswer({...input, returnedModel:"another/model"}), null);
  const alias = {...selection, model:"openrouter/free"};
  assert.equal(recordWorkbenchAnswer({...input, selection:alias, returnedModel:alias.model}), null);
  assert.equal(recordWorkbenchAnswer({...input, response:"malformed"}).state, "failed");
});

test("offline sample separates the answer format from the expected value", () => {
  const { checkManualTrial } = require("../web/harness-capabilities.js");
  assert.deepEqual(checkManualTrial('{"answer":"blue","handoff":"The tile is blue."}'),
    { state: "passed", issue: null, answer: "match" });
  assert.deepEqual(checkManualTrial('{"answer":"green","handoff":"Different color."}'),
    { state: "passed", issue: null, answer: "mismatch" });
  assert.deepEqual(checkManualTrial('{"answer":"blue"}'),
    { state: "failed", issue: "answer-or-handoff", answer: "not-checked" });
  assert.deepEqual(checkManualTrial("x".repeat(64001)),
    { state: "failed", issue: "response-size", answer: "not-checked" });
});
