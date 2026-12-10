import assert from "node:assert/strict";
import test from "node:test";
import {runPiPreview} from "./preview.mjs";
import {createOllamaPiTransport} from "./ollama.mjs";

test("selected Qwen edits the approved attached Markdown in Pi without overwriting or exposing it up front",async () => {
  const modelId="qwen3:4b";
  const original="# Draf\n\nKeep this note.\n";
  const revised="# Draft\n\nKeep this note.\n";
  const calls=[];
  const t=await createOllamaPiTransport({modelId,fetcher:async (url,opts)=>{
    if (url.endsWith("/tags")) return Response.json({models:[{name:modelId,digest:"a".repeat(64),size:2500000000}]});
    if (url.endsWith("/show")) return Response.json({capabilities:["tools"]});
    const req=JSON.parse(opts.body);
    calls.push(req);
    const name=calls.length===1 ? "read_approved_excerpt" : "propose_document_edit";
    const args=calls.length===1 ? {id:"draft"} : {text:revised};
    return Response.json({model:modelId,done:true,message:{role:"assistant",content:"",
      tool_calls:[{type:"function",function:{name,arguments:args}}]}});
  }});
  const result=await runPiPreview({...t,task:"Fix the typo in the title.",documentName:"notes.md",
    sources:[{id:"draft",text:original}]});
  assert.equal(result.status,"document-edit-ready");
  assert.deepEqual(result.documentEdit,{name:"notes.md", before:original, after:revised, saved:false});
  assert.equal(result.proposal,null);
  assert.deepEqual(calls[0].tools.map(tool=>tool.function.name),["read_approved_excerpt"]);
  assert.deepEqual(calls[1].tools.map(tool=>tool.function.name),["propose_document_edit"]);
  assert.equal(calls[0].think,true);
  assert.ok(!JSON.stringify(calls[0]).includes("Keep this note"));
  assert.equal(calls[1].messages.at(-1).content,original);
});

test("document-edit mode rejects unsafe names and multiple sources before contacting a model",async () => {
  const model={id:"fixture",api:"openai-completions",provider:"fixture"};
  const source={id:"draft",text:"hello"};
  let calls=0;
  const base={task:"Edit the note",model,streamFn:()=>{ calls++; }};
  await assert.rejects(runPiPreview({...base,documentName:"../notes.md",sources:[source]}),/document/i);
  await assert.rejects(runPiPreview({...base,documentName:"notes.md",sources:[source,{id:"x",text:"other"}]}),/document/i);
  assert.equal(calls,0);
});
