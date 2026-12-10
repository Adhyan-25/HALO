"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { runDocumentHarness } = require("../web/harness-controller.js");
const source = [{ id: "attendance", text: "Students need 75% attendance in this sample policy." }];

test("two controller adapters can use the same approved-document tools", async () => {
  for (const includeSearch of [true, false]) {
    let invocations = 0;
    const result = await runDocumentHarness({
      question: "What is the attendance requirement?", sources: source,
      controller: async ({ observations, actions }) => {
        invocations++;
        assert.deepEqual(actions, ["search", "read", "answer"]);
        if (includeSearch && !observations.length) return { type: "search", query: "attendance" };
        if (!observations.some(x=>x.type==="read")) return { type: "read", id: "attendance" };
        return JSON.stringify({ type: "answer", text:"75% in the sample policy.", citations:["attendance"] });
      },
    });
    assert.equal(result.state, "completed");
    assert.equal(invocations, includeSearch ? 3 : 2);
    assert.deepEqual(result.citations, ["attendance"]);
  }
});

test("rejects unapproved tools, unopened citations, unexpected fields and outside reads", async () => {
  for (const action of [
    { type:"run_shell", command:"version" },
    { type:"read", id:"../other" },
    { type:"read", id:"attendance", command:"anything" },
    { type:"answer", text:"75%?", citations:["attendance"] },
  ]) {
    const result = await runDocumentHarness({ question:"Rules?", sources:source, controller:async()=>action });
    assert.equal(result.state,"blocked");
    assert.deepEqual(result.trace,[]);
  }
});

test("stops at turn cap and never exposes the source before an approved read", async () => {
  let calls = 0;
  const result = await runDocumentHarness({ question:"Rules?", sources:source, maxTurns:2, controller:async input=>{
    calls++;
    assert.doesNotMatch(JSON.stringify(input), /75%/);
    return { type:"search", query:"student" };
  }});
  assert.equal(calls,2);
  assert.equal(result.state,"turn-limit");
  assert.equal(result.trace.length,2);
});

test("offline document example returns only matching source text and a trace", async () => {
  const { runPastedDocumentTrial } = require("../web/harness-controller");
  const run = await runPastedDocumentTrial({ query: "attendance", document: "Classes meet on Monday.\nAttendance is 75%.\nEnrollment closes Friday." });
  assert.equal(run.state, "completed");
  assert.equal(run.answer, "Attendance is 75%.");
  assert.deepEqual(run.trace.map(entry => entry.type), ["search", "read"]);
  assert.deepEqual(run.citations, ["section-2"]);
});

test("offline document example rejects invalid input and does not hallucinate on a miss", async () => {
  const { runPastedDocumentTrial } = require("../web/harness-controller");
  assert.equal((await runPastedDocumentTrial({ query: "attendance", document: "Finance reports quarterly." })).state, "no-match");
  assert.equal((await runPastedDocumentTrial({ query: "", document: "Attendance is 75%." })).state, "invalid-input");
  assert.equal((await runPastedDocumentTrial({ query: "x", document: "a".repeat(24001) })).state, "invalid-input");
});

const { checkActionReplay } = require("../web/harness-controller.js");
const validReplay = [
  { type: "search", query: "opening" },
  { type: "read", id: "desk-hours" },
  { type: "answer", text: "9:00 AM", citations: ["desk-hours"] },
];

test("pasted fixture trace verifies the action chain separately from the answer", async () => {
  const run = await checkActionReplay(JSON.stringify(validReplay));
  assert.deepEqual(run, { state: "passed", answer: "match" });
  const wrong = validReplay.map((action, i) => i === 2 ? { ...action, text: "8:00 AM" } : action);
  assert.deepEqual(await checkActionReplay(JSON.stringify(wrong)), { state: "passed", answer: "mismatch" });
});

test("pasted fixture trace rejects malformed, out-of-order, oversized, or non-fixture actions", async () => {
  for (const raw of ["not JSON", " ".repeat(8501), "{}", JSON.stringify([...validReplay, validReplay[0]])]) {
    assert.equal((await checkActionReplay(raw)).issue, "input");
  }
  for (const actions of [
    [validReplay[1], validReplay[0], validReplay[2]],
    [validReplay[0], { type: "read", id: "unapproved" }, validReplay[2]],
    [validReplay[0], { type: "read", id: "desk-hours", extra: true }, validReplay[2]],
    [validReplay[0], validReplay[1], { ...validReplay[2], citations: ["desk-hours", "unopened"] }],
    [validReplay[0], validReplay[1], { ...validReplay[2], citations: ["desk-hours", "desk-hours"] }],
  ]) {
    assert.deepEqual(await checkActionReplay(JSON.stringify(actions)), { state: "failed", issue: "actions" });
  }
  const miss = [{ type: "search", query: "nothing relevant" }, ...validReplay.slice(1)];
  assert.deepEqual(await checkActionReplay(JSON.stringify(miss)), { state: "failed", issue: "search" });
});
