const test = require("node:test");
const assert = require("node:assert/strict");
const {execute,preflight}=require("../web/general-workflow.js");
const local={id:"local",label:"Local",model:"demo",isCloud:false,connected:true};
const cloud={id:"cloud",label:"Cloud",model:"demo",isCloud:true,connected:true,rates:{in:1,out:2}};
const options={goal:"Explain a binary search.",models:[local,cloud],primaryId:"local",cloudId:"cloud"};
test("estimate separates first stage, retry cap, unknown context, and measured spend",()=>{
 const estimate=preflight(options);
 assert.equal(estimate.stage,"solve"); assert.equal(estimate.baseCallsMin,2); assert.equal(estimate.maxAttempts,36);
 const [a,b]=estimate.routes;
 assert.equal(a.costHigh,0); assert.equal(a.contextLimit,null); assert.equal(a.blocked,null);
 assert.ok(b.costHigh>b.costLow); assert.equal(b.reservedTokens,b.inputHigh+b.outputMax);
 const planned=preflight({...options,strategy:"planned"});
 assert.deepEqual([planned.stage,planned.baseCallsMin,planned.baseCallsMax],["plan",3,13]);
});
test("estimate explains context, cost, token, connection, and policy exclusions",()=>{
 const pinned={...options,policy:"strong",models:[cloud]};
 const reason=overrides=>preflight({...pinned,...overrides}).routes[0].blocked;
 assert.match(reason({budget:1}),/token allowance/);
 assert.match(reason({costLimit:0}),/dollar allowance/);
 assert.match(reason({models:[{...cloud,rates:null}],costLimit:1}),/Prices are unknown/);
 assert.match(reason({models:[{...cloud,contextTokens:128}]}),/context limit/);
 assert.match(reason({models:[{...cloud,connected:false}]}),/Not connected/);
 assert.match(reason({eligibleModel:()=>false}),/Strict Zero Cost/);
 assert.equal(preflight({...options,policy:"local"}).routes[0].id,"local");
 assert.match(preflight({...options,policy:"local"}).routes[1].blocked,/routing policy/);
});
test("cloud admission estimate uses the same first-stage reservation as execution",async()=>{
 const opts={...options,policy:"strong",models:[cloud]};
 const [estimate]=preflight(opts).routes;
 const run=await execute({...opts,call:async (_model,_prompt,stage)=>({input_tokens:100,output_tokens:30,text:JSON.stringify(
   stage==="assess"?{passed:true,issues:[],explanation:"Good"}:{answer:"Binary search halves the search range.",handoff:"Halve the range."})})});
 assert.equal(run.status,"completed");
 assert.equal(run.steps[0].reserved_cloud_tokens,estimate.reservedTokens);
});
