const test = require("node:test");
const assert = require("node:assert/strict");

async function request(provider) {
  const {POST} = await import("../api/relay.mjs");
  return POST(new Request("https://halo.example/api/relay",{
    method:"POST", headers:{"Content-Type":"application/json","Accept":"application/x-ndjson","X-HALO-Stream":"1"},
    body:JSON.stringify({provider,model:"fixture",prompt:"test",stage:"reply",api_key:"fixture-key"}),
  }));
}

const fixtures = {
  gemini:[
    {candidates:[{content:{parts:[{text:"hidden",thought:true},{text:"Hi 🌍"}]}}]},
    {candidates:[{content:{parts:[{text:"!"}]},finishReason:"MAX_TOKENS"}],
      usageMetadata:{promptTokenCount:4,candidatesTokenCount:3,thoughtsTokenCount:1}},
  ],
  anthropic:[
    {type:"message_start",message:{usage:{input_tokens:4}}},
    {type:"content_block_delta",delta:{type:"thinking_delta",thinking:"hidden"}},
    {type:"content_block_delta",delta:{type:"text_delta",text:"Hi 🌍"}},
    {type:"content_block_delta",delta:{type:"text_delta",text:"!"}},
    {type:"message_delta",delta:{stop_reason:"max_tokens"},usage:{output_tokens:4}},
    {type:"message_stop"},
  ],
};
for (const provider of ["openai","groq","openrouter"]) fixtures[provider] = [
  {choices:[{delta:{reasoning:"hidden",content:"Hi 🌍"}}]},
  {choices:[{delta:{content:"!"},finish_reason:"length"}]},
  {choices:[],usage:{prompt_tokens:4,completion_tokens:4}},
  "[DONE]",
];

for (const [provider,events] of Object.entries(fixtures)) {
  test(provider+" delivers visible text before completion and preserves usage",{timeout:5000},async t=>{
    let source;
    t.mock.method(globalThis,"fetch",async (url,opts)=>{
      if (provider==="gemini") assert.match(url,/:streamGenerateContent\?alt=sse$/);
      else assert.equal(JSON.parse(opts.body).stream,true);
      return new Response(new ReadableStream({start(c){source=c;}}),{headers:{"Content-Type":"text/event-stream"}});
    });
    const response = await request(provider);
    assert.match(response.headers.get("content-type"),/ndjson/);
    const reader = response.body.getReader();
    function send(event){
      const bytes=Buffer.from(": heartbeat\r\ndata: "+(typeof event==="string"?event:JSON.stringify(event))+"\r\n\r\n");
      const cut=bytes.indexOf(0xf0)+2;
      source.enqueue(bytes.subarray(0,cut));
      source.enqueue(bytes.subarray(cut));
    }
    const index=events.findIndex(e=>JSON.stringify(e).includes("Hi"));
    events.slice(0,index+1).forEach(send);
    const next=async()=>JSON.parse(new TextDecoder().decode((await reader.read()).value));
    assert.deepEqual(await next(),{delta:"Hi 🌍"});
    events.slice(index+1).forEach(send);
    source.close();
    assert.deepEqual(await next(),{delta:"!"});
    assert.deepEqual((await next()).result,{text:"Hi 🌍!",input_tokens:4,output_tokens:4,
      model:"fixture",auth_source:"byok",stop_reason:"output-limit"});
    assert.equal((await reader.read()).done,true);
  });
}

test("interrupted cloud replies fail without exposing upstream details",async t=>{
  t.mock.method(globalThis,"fetch",async()=>new Response('data: {"error":{"message":"private"}}\n\n',
    {headers:{"Content-Type":"text/event-stream"}}));
  const event=JSON.parse(await (await request("openrouter")).text());
  assert.equal(event.status,502);
  assert.doesNotMatch(event.error,/private/);
  assert.equal(event.result,undefined);
});

test("closing a partial reply cancels its cloud reader",async t=>{
  let cancelled = false;
  t.mock.method(globalThis,"fetch",async()=>new Response(new ReadableStream({
    start(controller) {
      controller.enqueue(new TextEncoder().encode('data: {"choices":[{"delta":{"content":"first"}}]}\n\n'));
    },
    cancel() { cancelled = true; },
  }),{headers:{"Content-Type":"text/event-stream"}}));
  const reader = (await request("openrouter")).body.getReader();
  assert.deepEqual(JSON.parse(new TextDecoder().decode((await reader.read()).value)), {delta:"first"});
  await reader.cancel();
  assert.equal(cancelled,true);
});
