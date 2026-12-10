const {test} = require("node:test");
const assert = require("node:assert/strict");
const HaloTasks = require("../web/general-workflow.js");

test("relay classifies only documented OpenRouter 429s with bounded retry hints", async t => {
  const {POST} = await import("../api/relay.mjs");
  let response;
  const transport = t.mock.method(globalThis, "fetch", async (url, init) => {
    assert.equal(url, "https://openrouter.ai/api/v1/chat/completions");
    const data = JSON.parse(init.body);
    assert.equal(data.provider.allow_fallbacks, false);
    assert(Object.values(data.provider.max_price).every(n => n === 0));
    assert.equal(data.model, "openrouter/free");
    return response;
  });
  const now = Date.now();
  const request = () => POST(new Request("https://halo.invalid/api/relay", {
    method:"POST",headers:{"content-type":"application/json"},
    body:JSON.stringify({provider:"openrouter", model:"openrouter/free", stage:"reply", api_key:"fake",
      prompt:"synthetic", strict_zero_cost:true}),
  }));
  for (const [source, expected, headers, wait] of [
    ["openrouter_free_tier_per_minute", "account", {"X-RateLimit-Reset":String(now+20000)}, 20],
    ["upstream_provider_shared_pool", "upstream", {"Retry-After":"28"}, 28],
    ["invented-source", "unknown", {}, null],
  ]) {
    response = Response.json({error:{message:"do not expose upstream data",metadata:{limit_source:source, raw:"do not expose"}}}, {status:429, headers});
    const result = await request();
    assert.equal(result.status,429);
    const data = await result.json();
    assert.equal(data.code,"OPENROUTER_THROTTLED");
    assert.equal(data.rate_limit_scope,expected);
    assert.equal(data.retry_after_seconds,wait);
    assert(!JSON.stringify(data).includes("do not expose"));
    if (expected === "account") assert.match(data.error,/other free OpenRouter models share/i);
  }
  assert.equal(transport.mock.callCount(),3);
});

test("the workflow stops a throttled run before retry or automatic transfer to another model", async () => {
  const attempts=[];
  const common = {connected:true, rates:{in:0,out:0}};
  const models = [
    {...common,id:"openrouter:openrouter/free",provider:"openrouter",model:"openrouter/free",isCloud:true},
    {...common,id:"openrouter:other/model:free",provider:"openrouter",model:"other/model:free",isCloud:true},
  ];
  const result=await HaloTasks.execute({goal:"A synthetic task",policy:"adaptive",primaryId:models[0].id,
    budget:10000,models,strategy:"direct",call:async entry=>{
      attempts.push(entry.id);
      throw Object.assign(new Error("Throttled fixture"),{code:"OPENROUTER_THROTTLED",rateLimitScope:"account"});
    },
  });
  assert.equal(result.status,"failed");
  assert.equal(result.openrouter_throttle,"account");
  assert.deepEqual(attempts,[models[0].id]);
  assert.equal(result.error,"Throttled fixture");
});
