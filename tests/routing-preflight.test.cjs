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

test("Workbench does not treat a catalogue listing or free-tier label as configured admission data",()=>{
 const fs=require("node:fs");
 const vm=require("node:vm");
 const models=[
  {...local,provider:"ollama"},
  {...cloud,provider:"openrouter",rates:null,catalogue:{contextTokens:64000,prices:{prompt:0,completion:0}}},
  {...cloud,id:"groq",provider:"groq",tag:"Free tier eligible",rates:null},
  {...cloud,id:"bundled",provider:"gemini"}
 ];
 const context=vm.createContext({HaloDocumentHarness:require("../web/harness-controller.js"),MODELS:models,selectedSlots:{primary:local.id,cloud:cloud.id},
  routingPool:Object.fromEntries(models.map(model=>[model.id,{enabled:true}])),
  runtimeInfo:{runtime:"local"},isModelReady:()=>true,
  HaloRoutingPreferences:{ollamaVersion:()=>null,adapterEfforts:()=>[]}});
 vm.runInContext(fs.readFileSync(require.resolve("../web/task-routing-ui.js"),"utf8"),context);
 const estimate=()=>Object.fromEntries(preflight({...options,costLimit:1,models:context.taskModels("adaptive")}).routes.map(row=>[row.id,row]));
 const initial=estimate();
 assert.equal(initial.local.costHigh,0);
 assert.equal(initial.bundled.contextLimit,null);
 assert.ok(initial.bundled.costHigh>0);
 for(const id of ["cloud","groq"]){
  assert.equal(initial[id].contextLimit,null);
  assert.equal(initial[id].costHigh,null);
  assert.match(initial[id].blocked,/Prices are unknown/);
 }
 Object.assign(context.routingPool.cloud,{input:"0.5",output:"",context:"8192"});
 const partial=estimate().cloud;
 assert.equal(partial.contextLimit,8192);
 assert.match(partial.blocked,/Prices are unknown/);
 context.routingPool.cloud.output="1";
 const configured=estimate().cloud;
 assert.ok(configured.costHigh>0);
 assert.equal(configured.blocked,null);
});

test("automatic or manual model bounds cap the output and fit the complete request", async()=>{
 const bounded={...local,provider:"ollama",contextTokens:1536,maxOutputTokens:420};
 const opts={...options,goal:"Explain binary search.",models:[bounded],call:async(_,p,s,c,limit)=>{
   assert.equal(c.localContext,1536);
   assert.ok(limit<=420);
   return {text:JSON.stringify(s==="assess"?{passed:true,issues:[],explanation:"Good"}:{answer:"An answer.",handoff:"Short."})};
 }};
 const route=preflight(opts).routes[0];
 assert.equal(route.outputMax,420);
 assert.equal(route.blocked,null);
 assert.ok(route.reservedTokens<=1536);
 assert.equal((await execute(opts)).status,"completed");
});

test("automatic limits accept fresh model metadata but do not assume prices or free access",()=>{
 const fs=require("node:fs");
 const vm=require("node:vm");
 const env=vm.createContext({
   HaloDocumentHarness:require("../web/harness-controller.js"),
   modelCatalogue:{current:()=>({status:"fresh"})},
   catalogueMetadata:()=>({contextTokens:8192,maxOutputTokens:350,prices:{prompt:0,completion:0}})
 });
 vm.runInContext(fs.readFileSync(require.resolve("../web/task-routing-ui.js"),"utf8"),env);
 const [auto,advanced,offline]=JSON.parse(vm.runInContext(`JSON.stringify([
   modelRunLimits({provider:"openrouter",isCloud:true},{}),
   modelRunLimits({provider:"openrouter",isCloud:true},{context:12000,reply:200}),
   modelRunLimits({provider:"ollama",isCloud:false},{})
 ])`,env));
 assert.deepEqual(auto,{contextTokens:8192,maxOutputTokens:350});
 assert.deepEqual(advanced,{contextTokens:8192,maxOutputTokens:200});
 assert.deepEqual(offline,{contextTokens:4096,maxOutputTokens:null});
});
