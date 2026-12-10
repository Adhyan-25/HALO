import assert from "node:assert/strict";
import test from "node:test";
import { runPiPreview } from "./preview.mjs";
import { createGeminiPiTransport } from "./gemini.mjs";

const key = "synthetic-key-never-sent";
const modelId = "gemini-3.5-flash-lite";
const endpoint = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:streamGenerateContent?alt=sse";
const excerpt = 'export const title = "old";';
const diff = '--- a/src/title.js\n+++ b/src/title.js\n@@ -1 +1 @@\n-export const title = "old";\n+export const title = "new";\n';
const parameters = { modelId, apiKey: key };
const sse = part => new Response("data: " + JSON.stringify({
  candidates: [{ content: { role: "model", parts: [part] }, finishReason: "STOP" }],
}) + "\n\n", { headers: { "content-type": "text/event-stream" } });

test("real Pi + pinned Gemini transport pairs one approved excerpt with a safe unapplied patch", async () => {
  const requests = [];
  const transport = createGeminiPiTransport({ ...parameters, cloudConsent: true, fetch: async (url, init) => {
    assert.equal(String(url), endpoint);
    assert.equal(init.redirect, "error");
    assert.equal(new Headers(init.headers).get("x-goog-api-key"), key);
    requests.push(JSON.parse(init.body));
    if (requests.length === 1) return sse({ thoughtSignature: "c3ludGhldGlj", functionCall: { name: "read_approved_excerpt", args: { id: "title-1" } } });
    return sse({ functionCall: { name: "propose_patch", args: { diff } } });
  } });
  const result = await runPiPreview({ ...transport, task: "Rename the title",
    sources: [{ id: "title-1", text: excerpt }, { id: "not-requested", text: "not approved for this tool turn" }],
  });
  assert.equal(result.status, "proposal-ready");
  assert.equal(result.proposal.diff, diff);
  assert.equal(result.proposal.applied, false);
  assert.equal(requests.length, 2);
  const [initial, next] = requests;
  assert.equal(initial.generationConfig.maxOutputTokens, 900);
  assert.equal(initial.generationConfig.thinkingConfig, undefined);
  assert.equal(initial.generationConfig.temperature, undefined);
  assert.deepEqual(initial.tools[0].functionDeclarations.map(tool => tool.name), ["read_approved_excerpt", "propose_patch"]);
  assert.ok(!JSON.stringify(initial).includes(excerpt));
  const calls = next.contents.flatMap(x => x.parts).filter(p => p.functionCall || p.functionResponse);
  assert.equal(calls[0].thoughtSignature, "c3ludGhldGlj");
  assert.equal(typeof calls[0].functionCall.id, "string");
  assert.equal(calls[0].functionCall.id, calls[1].functionResponse.id);
  assert.deepEqual(calls.map(x => {
    const {id, ...paired} = x.functionCall || x.functionResponse;
    return paired;
  }), [
    { name: "read_approved_excerpt", args: { id: "title-1" } },
    { name: "read_approved_excerpt", response: { output: excerpt } },
  ]);
  assert.ok(!JSON.stringify(next).includes("not approved for this tool turn"));
});

test("missing consent, nonselected model, and missing key stop before fetch", async () => {
  let attempts = 0;
  const fetch = () => { attempts++; throw new Error("network disabled"); };
  assert.throws(() => createGeminiPiTransport({ ...parameters, fetch }), /consent/i);
  assert.throws(() => createGeminiPiTransport({ ...parameters, cloudConsent: true, modelId: "gemini-flash-latest", fetch }), /model/i);
  assert.throws(() => createGeminiPiTransport({ ...parameters, cloudConsent: true, apiKey: "", fetch }), /credential/i);
  const { model, streamFn } = createGeminiPiTransport({ ...parameters, cloudConsent: true, fetch });
  await assert.rejects(async () => streamFn({ ...model, baseUrl: "https://example.test" }, {}, {}), /model/i);
  assert.equal(attempts, 0);
});

test("provider errors do not retry or surface upstream secrets or prompt echoes", async () => {
  let attempts = 0;
  const echoed = "private-provider-echo";
  const transport = createGeminiPiTransport({ ...parameters, cloudConsent: true, fetch: async () => {
    attempts++;
    return new Response(JSON.stringify({ error: { code: 429, message: echoed, status: "RESOURCE_EXHAUSTED" } }),
      { status: 429, headers: { "content-type": "application/json" } });
  } });
  const result = await runPiPreview({ ...transport, task: "Change the title" });
  assert.equal(attempts, 1);
  assert.equal(result.status, "model-error");
  assert.equal(result.proposal, null);
  assert.equal(result.answer, "");
  assert.ok(!JSON.stringify(result).includes(echoed));
});

test("the same attached Markdown edit returns an unsaved replacement through Gemini", async () => {
  const requests=[];
  const before="# Draf\n\nKeep this note.\n", after="# Draft\n\nKeep this note.\n";
  const t=createGeminiPiTransport({...parameters,cloudConsent:true,fetch:async (_,opts)=>{
    requests.push(JSON.parse(opts.body));
    return sse({functionCall:requests.length===1
      ? {name:"read_approved_excerpt",args:{id:"draft"}}
      : {name:"propose_document_edit",args:{text:after}}});
  }});
  const result=await runPiPreview({...t,task:"Fix the typo in the title.",documentName:"notes.md",
    sources:[{id:"draft",text:before}]});
  assert.equal(result.status,"document-edit-ready");
  assert.deepEqual(result.documentEdit,{name:"notes.md",before,after,saved:false});
  assert.equal(requests.length,2);
  assert.ok(!JSON.stringify(requests[0]).includes("Keep this note"));
  assert.equal(requests[1].contents.flatMap(x=>x.parts).find(x=>x.functionResponse).functionResponse.response.output,before);
});
