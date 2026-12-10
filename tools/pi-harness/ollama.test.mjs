import assert from "node:assert/strict";
import test from "node:test";
import { runPiPreview } from "./preview.mjs";
import * as local from "./ollama.mjs";

const modelId = "qwen3:4b";
const digest = "a".repeat(64);
const expectedPatch = "--- a/title.txt\n+++ b/title.txt\n@@ -1 +1 @@\n-old title\n+new title\n";
const call = (name, args) => ({type:"function", function:{name, arguments:args}});

function daemon({cloud=false, caps=["completion","tools"], replaceDigest=false, reply} = {}) {
  const seen = [];
  const fetcher = async (url, options) => {
    assert.ok(url.startsWith("http://127.0.0.1:11434/api/"));
    assert.equal(options.redirect, "error");
    assert.equal(options.headers?.Authorization, undefined);
    const path = new URL(url).pathname;
    const body = options.body && JSON.parse(options.body);
    if (path === "/api/tags")
      return Response.json({models:[{name:modelId, size:2500000000, digest:replaceDigest && seen.length ? "b".repeat(64):digest,
        remote_host:cloud ? "https://remote.invalid" : undefined}]});
    if (path === "/api/show")
      return Response.json({capabilities:caps});
    assert.equal(path, "/api/chat");
    seen.push(body);
    if (reply) return reply();
    const tool = seen.length === 1 ? call("read_approved_excerpt",{id:"title"})
      : call("propose_patch",{diff:expectedPatch});
    return Response.json({model:modelId,done:true,done_reason:"stop",
      message:{role:"assistant",content:"",tool_calls:[tool]}});
  };
  return {fetcher, seen};
}

async function session(f) {
  const t = await local.createOllamaPiTransport({modelId, fetcher:f.fetcher});
  return runPiPreview({ ...t, task:"Change the sample title", sources:[{id:"title",text:"old title"}] });
}

test("native Ollama calls Pi tools and receives the approved result before proposing an unapplied edit", async () => {
  const f=daemon();
  const r=await session(f);
  assert.equal(r.status,"proposal-ready");
  assert.equal(r.proposal.diff,expectedPatch);
  assert.equal(r.proposal.applied,false);
  assert.equal(f.seen.length,2);
  assert.equal(f.seen[0].model,modelId);
  assert.equal(f.seen[0].stream,false);
  assert.deepEqual(f.seen[0].tools.map(t=>t.function.name),["read_approved_excerpt","propose_patch"]);
  assert.ok(!JSON.stringify(f.seen[0]).includes("old title"));
  assert.deepEqual(f.seen[1].messages.at(-1),{role:"tool",tool_name:"read_approved_excerpt",content:"old title"});
  assert.equal(f.seen[1].messages.at(-2).tool_calls[0].function.arguments.id,"title");
});

test("cloud, missing tools, changed digest and oversized replies do not return an applied patch",async () => {
  for (const f of [daemon({cloud:true}),daemon({caps:["completion"]})]) {
    await assert.rejects(session(f),/local|tool/i);
    assert.equal(f.seen.length,0);
  }
  const changed=daemon({replaceDigest:true});
  assert.equal((await session(changed)).status,"model-error");
  assert.equal(changed.seen.length,1);
  const oversized=daemon({reply:()=>new Response("x".repeat(262145))});
  assert.equal((await session(oversized)).status,"model-error");
});
