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
