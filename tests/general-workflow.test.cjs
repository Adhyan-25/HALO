const { test } = require("node:test");
const assert = require("node:assert/strict");
const H = require("../web/general-workflow.js");
const models = [
  { id:"cheap", model:"cheap", label:"Cheap", provider:"fake", isCloud:true, connected:true, rates:{in:0.1,out:0.2} },
  { id:"strong", model:"strong", label:"Strong", provider:"fake", isCloud:true, connected:true, rates:{in:2,out:4} }
];
const reply = (value, n=20) => ({text:JSON.stringify(value), input_tokens:n, output_tokens:n});
const answer = value => ({answer:value, handoff:value});
const judge = { passed:true, explanation:"Meets the requested deliverable.", issues:[] };
function options(extra={}) {
  return {goal:"Explain why the sky is blue.", policy:"adaptive", budget:100000, models,
    call:async(entry,prompt,stage) => reply(stage==="assess" ? judge : answer("Rayleigh scattering.")), ...extra};
}
test("a question returns a general answer with separate assessment",async()=>{
  const r=await H.execute(options());
  assert.equal(r.status,"completed");
  assert.match(r.result,/Rayleigh/);
  assert.equal(r.workflow,"general");
  assert.equal(r.steps.filter(s=>s.stage==="plan").length,0);
  assert.equal(r.evaluation,"Model assessed; not fact verified");
  assert.equal(r.metrics.cloud_tokens,80);
});
test("a simple assessment compares the request with the answer without redundant task instructions",async()=>{
  const goal="Add two and three. Give just the number.";
  const run=await H.execute(options({goal,call:async(m,p,stage)=>{
    if(stage==="solve")return reply(answer("5"));
    assert.deepEqual(JSON.parse(p.split("\n")[1]),{request:goal,candidate:"5"});
    return reply(judge);
  }}));
  assert.equal(run.status,"completed");
  assert.equal(run.result,"5");
});
test("unknown prices sort after local, confirmed free, and priced models",()=>{
  const sorted=H.rankModels([{...models[0],id:"unknown",rates:null},models[0],
    {...models[0],id:"free",freeConfirmed:true}, {...models[0],id:"local",isCloud:false}]);
  assert.deepEqual(sorted.map(m=>m.id),["local","free","cheap","unknown"]);
});
test("disconnected provider models never enter routing",async()=>{
  const r=await H.execute(options({models:[{...models[0],connected:false},{...models[1],connected:false}]}));
  assert.equal(r.status,"failed"); assert.equal(r.steps.length,0);
});
test("zero budget blocks requests before calling provider",async()=>{
  let calls=0; const r=await H.execute(options({budget:0,call:async()=>{calls++;}}));
  assert.equal(calls,0); assert.equal(r.status,"failed");
});
test("model eligibility applies to the initial stage and every fallback", async () => {
  const calls = [];
  const run = await H.execute(options({
    eligibleModel: model => model.id === "strong",
    noEligibleMessage: "No verified free route is available.",
    call: async model => { calls.push(model.id); return reply({ invalid: true }); }
  }));
  assert.equal(run.status, "failed");
  assert.deepEqual(calls, ["strong", "strong"]);
  const blocked = await H.execute(options({
    eligibleModel: () => false,
    noEligibleMessage: "No verified free route is available.",
    call: async () => assert.fail("Ineligible model reached inference")
  }));
  assert.equal(blocked.error, "No verified free route is available.");
});
test("unknown usage halts further cloud inference, including assessment",async()=>{
  let calls=0; const r=await H.execute(options({call:async()=>{calls++; return {text:JSON.stringify(answer("Draft"))};}}));
  assert.equal(calls,1); assert.equal(r.metrics.cloud_tokens,null); assert.equal(r.status,"partial");
  assert.equal(r.result,""); assert.equal(r.partial_results.length,1);
});
test("malformed answer retries once then escalates only that stage",async()=>{
  const calls=[]; const r=await H.execute(options({call:async(m,p,s)=>{
    calls.push([m.id,s]); return m.id==="cheap"&&s==="solve" ? reply({wrong:true}) : reply(s==="assess"?judge:answer("Completed"));
  }}));
  assert.equal(r.status,"completed");
  assert.deepEqual(calls.slice(0,3),[["cheap","solve"],["cheap","solve"],["strong","solve"]]);
});
test("complex plan validates dependencies and only sends relevant predecessor handoffs",async()=>{
  const calls=[]; const r=await H.execute(options({goal:"Compare two approaches and then design a rollout plan.",
    call:async(m,p,s,c)=>{
      calls.push({s,p,c});
      if(s==="plan")return reply({steps:[
        {id:"s1",title:"Compare",instruction:"Compare approaches",depends_on:[],criteria:["Tradeoffs"]},
        {id:"s2",title:"Rollout",instruction:"Design rollout",depends_on:["s1"],criteria:["Stages"]}
      ]});
      return reply(s==="assess"?judge:answer(s==="synthesize"?"Combined answer":"Step answer"));
    }}));
  assert.equal(r.plan.length,2); assert.equal(r.status,"completed");
  const solve=calls.filter(x=>x.s==="solve");
  assert.match(solve[1].p,/Step answer/); assert.equal(solve[0].c.dependencies.length,0);
  assert.equal(r.metrics.cloud_tokens,calls.length*40);
});
test("cycles, future dependencies and more than five steps are rejected",()=>{
  assert.throws(()=>H.checkPlan({steps:[{id:"a",title:"a",instruction:"a",depends_on:["a"],criteria:["x"]}]}));
  assert.throws(()=>H.checkPlan({steps:Array.from({length:6},(_,i)=>({id:"s"+i,title:"t",instruction:"i",depends_on:[],criteria:["x"]}))}));
});
test("failed assessment sends feedback into repair, without rerunning dependencies",async()=>{
  let solve=0,assess=0;
  const r=await H.execute(options({call:async(m,p,s)=>{
    if(s==="assess")return reply(++assess===1?{passed:false,explanation:"Missing mechanism",issues:["Explain mechanism"]}:judge);
    solve++; if(solve>1)assert.match(p,/Explain mechanism/);
    return reply(answer("Scattering mechanism"));
  }}));
  assert.equal(r.status,"completed"); assert.equal(solve,2); assert.equal(assess,2);
});
test("explicit pinned policy uses only the selected model",async()=>{
  const calls=[]; await H.execute(options({policy:"local",primaryId:"strong",call:async(m,p,s)=>{
    calls.push(m.id); return reply(s==="assess"?judge:answer("Answer"));
  }})); assert.ok(calls.every(id=>id==="strong"));
});
test("invalid input fails without network calls",async()=>{
  await assert.rejects(()=>H.execute(options({goal:""})),/task/i);
});
test("a dollar cap blocks unknown prices rather than treating them as free",async()=>{
  let calls=0;const r=await H.execute(options({costLimit:1,models:[{...models[0],rates:null}],
    call:async()=>{calls++;}}));
  assert.equal(calls,0);assert.match(r.error,/prices/);
});
test("a confirmed free model consumes quota tokens but no estimated API spend",async()=>{
  const r=await H.execute(options({costLimit:0,models:[{...models[0],freeConfirmed:true}]}));
  assert.equal(r.status,"completed");assert.equal(r.metrics.cloud_tokens,80);assert.equal(r.metrics.cloud_cost_usd,0);
});
test("price allowance includes assessment and stops rather than accepting an unassessed answer",async()=>{
  const r=await H.execute(options({costLimit:0.000001}));
  assert.equal(r.status,"failed");assert.match(r.error,/dollar/);
});
test("task dependencies are not rerun when the later task needs escalation",async()=>{
  const counts={s1:0,s2:0};
  const r=await H.execute(options({strategy:"planned",call:async(m,p,s,c)=>{
    if(s==="plan")return reply({steps:[
      {id:"s1",title:"One",instruction:"One",depends_on:[],criteria:["One"]},
      {id:"s2",title:"Two",instruction:"Two",depends_on:["s1"],criteria:["Two"]}
    ]});
    const task=JSON.parse(p.slice(p.indexOf("\n")+1)).task;
    if(s==="solve"){counts[task.id]++;if(task.id==="s2"&&m.id==="cheap")return reply({bad:true});}
    return reply(s==="assess"?judge:answer("Result"));
  }}));
  assert.equal(r.status,"completed");assert.equal(counts.s1,1);assert.equal(counts.s2,3);
});
test("planned Smart discards output-limited text and continues only the unfinished step",async()=>{
  const calls=[],counts={s1:0,s2:0};
  const r=await H.execute(options({strategy:"planned",call:async(m,p,s,c)=>{
    calls.push({model:m.id,prompt:p,stage:s,context:c});
    if(s==="plan")return reply({steps:[
      {id:"s1",title:"Prepare",instruction:"Prepare a dependency",depends_on:[],criteria:["Useful handoff"]},
      {id:"s2",title:"Finish",instruction:"Finish the requested analysis",depends_on:["s1"],criteria:["Complete analysis"]}
    ]});
    if(s==="assess")return reply(judge);
    const task=JSON.parse(p.slice(p.indexOf("\n")+1)).task;
    counts[task.id]++;
    if(task.id==="s1")return reply(answer("completed dependency handoff"));
    if(m.id==="cheap")return {text:JSON.stringify(answer("TRUNCATED_PRIVATE_PARTIAL")),input_tokens:24,output_tokens:30,stop_reason:"output-limit"};
    return reply(answer("Completed after continuation"));
  }}));
  assert.equal(r.status,"completed",r.error);
  assert.equal(counts.s1,1,"the completed dependency must not be run again");
  assert.equal(counts.s2,2,"the unfinished text step should continue on another eligible model");
  const retry=calls.find(c=>c.stage==="solve"&&c.model==="strong");
  assert.ok(retry);
  assert.match(retry.prompt,/completed dependency handoff/);
  assert.doesNotMatch(retry.prompt,/TRUNCATED_PRIVATE_PARTIAL/);
  assert.equal(r.result,"Completed after continuation");
  assert.equal(r.steps.some(step=>step.raw_text?.includes("TRUNCATED_PRIVATE_PARTIAL")),false);
  assert.equal(r.partial_results.some(step=>JSON.stringify(step).includes("TRUNCATED_PRIVATE_PARTIAL")),false);
  const measured=r.steps.filter(step=>step.status!=="skipped").reduce((sum,step)=>sum+(step.input_tokens||0)+(step.output_tokens||0),0);
  const cutoff=r.steps.find(step=>step.error_code==="OUTPUT_LIMIT");
  assert.ok(cutoff);
  assert.equal(cutoff.input_tokens,24);
  assert.equal(cutoff.output_tokens,30);
  assert.equal(r.metrics.cloud_tokens,measured,"the discarded response usage is still accounted");
});
for(const code of ["MODEL_CONTEXT_LIMIT","MODEL_QUOTA_LIMIT"]){
  test(`planned Smart continues the unfinished step after ${code}`,async()=>{
    const calls=[],counts={s1:0,s2:0};
    const r=await H.execute(options({strategy:"planned",call:async(m,p,s)=>{
      calls.push({model:m.id,prompt:p,stage:s});
      if(s==="plan")return reply({steps:[
        {id:"s1",title:"Prepare",instruction:"Prepare a dependency",depends_on:[],criteria:["Useful handoff"]},
        {id:"s2",title:"Finish",instruction:"Finish the requested analysis",depends_on:["s1"],criteria:["Complete analysis"]}
      ]});
      if(s==="assess")return reply(judge);
      const task=JSON.parse(p.slice(p.indexOf("\n")+1)).task;
      counts[task.id]++;
      if(task.id==="s1")return reply(answer("completed dependency handoff"));
      if(m.id==="cheap"){
        const error=new Error("DO_NOT_REUSE_PROVIDER_ERROR_DETAIL");
        error.code=code; error.input_tokens=18; error.output_tokens=0;
        throw error;
      }
      return reply(answer("Completed after provider limit"));
    }}));
    assert.equal(r.status,"completed",r.error);
    assert.equal(counts.s1,1,"the completed dependency must not be run again");
    assert.equal(counts.s2,2,"the same unfinished step should move to another eligible model");
    const replacement=calls.find(c=>c.stage==="solve"&&c.model==="strong").prompt;
    assert.match(replacement,/completed dependency handoff/);
    assert.doesNotMatch(replacement,/DO_NOT_REUSE_PROVIDER_ERROR_DETAIL/);
    assert.equal(r.result,"Completed after provider limit");
    const typedFailure=r.steps.find(step=>step.error_code===code);
    assert.ok(typedFailure);
    assert.equal(typedFailure.input_tokens,18);
    assert.equal(typedFailure.output_tokens,0);
    const measured=r.steps.filter(step=>step.status!=="skipped").reduce((sum,step)=>sum+(step.input_tokens||0)+(step.output_tokens||0),0);
    assert.equal(r.metrics.cloud_tokens,measured,"reported usage from the typed failure is retained");
  });
}
const cutoffReply = {text:"CUT_OFF_PAYLOAD",input_tokens:13,output_tokens:7,stop_reason:"output-limit"};
test("short Smart restarts only a cut-off review with the same completed answer",async()=>{
  const reviewer={...models[1],id:"peer",model:"peer"};
  const r=await H.execute(options({models:[...models,reviewer],call:async(m,p,s)=>{
    if(s==="solve")return reply(answer("Original answer"));
    return m.id==="strong"?cutoffReply:reply(judge);
  }}));
  assert.equal(r.status,"completed",r.error);
  assert.equal(r.result,"Original answer");
  assert.deepEqual(r.steps.map(s=>[s.stage,s.model_id]),[["solve","cheap"],["assess","strong"],["assess","peer"]]);
  const [,failed,replacement]=r.steps;
  assert.equal(failed.error_code,"OUTPUT_LIMIT");
  assert.equal(replacement.prompt,failed.prompt);
  assert.match(replacement.prompt,/Original answer/);
  assert.equal(replacement.check_method,"Separate model assessment");
  assert.equal(replacement.route.previousOutcome,"output-limit");
  assert.equal(replacement.route.transition,"switch");
  assert.equal(r.metrics.cloud_tokens,100);
  assert.doesNotMatch(JSON.stringify(r),/CUT_OFF_PAYLOAD/);
});
test("short Smart moves a cut-off answer to another eligible model once",async()=>{
  const r=await H.execute(options({call:async(m,p,s)=>s==="assess"?reply(judge):
    m.id==="cheap"?cutoffReply:reply(answer("Complete"))}));
  assert.equal(r.result,"Complete");
  assert.deepEqual(r.steps.filter(s=>s.stage==="solve").map(s=>s.model_id),["cheap","strong"]);
  assert.doesNotMatch(JSON.stringify(r),/CUT_OFF_PAYLOAD/);
});
test("Smart never promotes a candidate when all reviewers hit the output limit",async()=>{
  const r=await H.execute(options({call:async(m,p,s)=>s==="solve"?reply(answer("Awaiting review")):cutoffReply}));
  assert.equal(r.status,"partial");
  assert.equal(r.result,"");
  assert.equal(r.partial_results[0].assessed,false);
  assert.deepEqual(r.steps.map(s=>s.model_id),["cheap","strong","cheap"]);
  assert.match(r.error,/output limit/i);
});
test("a reviewer cutoff cannot override the cloud request limit or missing usage",async()=>{
  for(const missing of [false,true]){
    const r=await H.execute(options({routeBlock:(m,n)=>!missing&&n>=2?"Request limit":null,
      call:async(m,p,s)=>s==="solve"?reply(answer("Draft")):{...cutoffReply,output_tokens:missing?null:7}}));
    assert.equal(r.status,"partial");
    assert.equal(r.metrics.cloud_calls,2);
    assert.equal(r.steps.at(-1).status,"skipped");
    assert.match(r.error,missing?/usage is unknown/i:/request limit/i);
  }
});
test("Smart greeting cutoffs stay within the local backup pair",async()=>{
  const locals=["first","second"].map(id=>({id,model:id,provider:"ollama",isCloud:false,connected:true}));
  const r=await H.execute(options({goal:"Hi",models:[...locals,...models],call:async()=>cutoffReply}));
  assert.deepEqual(r.steps.map(s=>s.model_id),["first","second"]);
  assert.equal(r.status,"failed");
  assert.equal(r.metrics.cloud_calls,0);
});
test("direct GGUF keeps useful partial text only for a matching plain local reply",async()=>{
  const model={id:"ssd:local:example",provider:"ssd",model:"local:example",isCloud:false,connected:true,contextTokens:2048};
  const execute=(overrides={},response={})=>H.execute(options({
    models:[model],primaryId:model.id,pinnedDirect:true,policy:"local",
    call:async()=>({...cutoffReply,model:model.model,...response}),...overrides}));
  const run=await execute();
  assert.equal(run.status,"partial");
  assert.equal(run.result,cutoffReply.text);
  assert.equal(run.steps.length,1);
  assert.equal(run.steps[0].status,"partial");
  assert.equal(run.steps[0].output_tokens,7);
  assert.equal(run.metrics.cloud_calls,0);
  for(const rejected of [await execute({agent:true}),await execute({},{text:" "}),await execute({},{model:"other"})]){
    assert.equal(rejected.status,"failed");
    assert.equal(rejected.result,"");
  }
});
test("direct and manual selections stay pinned on short output cutoffs",async()=>{
  for(const mode of [{pinnedDirect:true,primaryId:"strong"},{selectStageModel:()=>"strong"}]){
    const r=await H.execute(options({...mode,call:async()=>cutoffReply}));
    assert.deepEqual(r.steps.map(s=>s.model_id),["strong"]);
    assert.equal(r.status,"failed");
  }
});
test("unknown quota usage stops later cloud continuation attempts",async()=>{
  const calls=[];
  const r=await H.execute(options({strategy:"planned",call:async(m,p,s)=>{
    calls.push({model:m.id,stage:s});
    if(s==="plan")return reply({steps:[
      {id:"s1",title:"Prepare",instruction:"Prepare a dependency",depends_on:[],criteria:["Useful handoff"]},
      {id:"s2",title:"Finish",instruction:"Finish the requested analysis",depends_on:["s1"],criteria:["Complete analysis"]}
    ]});
    if(s==="assess")return reply(judge);
    const task=JSON.parse(p.slice(p.indexOf("\n")+1)).task;
    if(task.id==="s1")return reply(answer("completed dependency handoff"));
    if(m.id==="cheap"){
      const error=new Error("Quota limit without usage data"); error.code="MODEL_QUOTA_LIMIT"; throw error;
    }
    return reply(answer("Should not reach another cloud model"));
  }}));
  assert.equal(r.status,"partial");
  assert.deepEqual(calls.filter(c=>c.stage==="solve"&&c.model!=="cheap"),[]);
  assert.equal(r.partial_results.some(step=>step.id==="s1"&&step.answer==="completed dependency handoff"),true);
  assert.equal(r.metrics.cloud_tokens,null);
  assert.match(r.error,/usage is unknown/i);
});
test("OpenRouter throttle remains a hard stop for planned Smart",async()=>{
  const calls=[];
  const r=await H.execute(options({strategy:"planned",models:[{...models[0],provider:"openrouter"},models[1]],call:async(m,p,s)=>{
    calls.push([m.id,s]);
    const error=new Error("Provider throttle"); error.code="OPENROUTER_THROTTLED"; throw error;
  }}));
  assert.equal(r.status,"failed");
  assert.deepEqual(calls,[["cheap","plan"]]);
  assert.equal(r.openrouter_throttle,"unknown");
});
test("direct requests do not switch models after a typed limit",async()=>{
  const calls=[];
  const r=await H.execute(options({pinnedDirect:true,primaryId:"selected",models:[{...models[0],id:"selected"},models[1]],call:async(m)=>{
    calls.push(m.id); const error=new Error("Context limit"); error.code="MODEL_CONTEXT_LIMIT"; throw error;
  }}));
  assert.equal(r.status,"failed");
  assert.deepEqual(calls,["selected"]);
});
test("high-effort assignments use fit and evidence while retaining completed handoffs",async()=>{
  const calls=[];
  const evidenceModels=[
    {...models[0], assignmentEvidence:{answer:"not tested",schema:"unknown"}},
    {...models[1], assignmentEvidence:{answer:"verified",schema:"provider-declared"}}
  ];
  const r=await H.execute(options({strategy:"planned",models:evidenceModels,call:async(m,p,s)=>{
    calls.push({model:m.id,stage:s,prompt:p});
    if(s==="plan")return reply({steps:[
      {id:"s1",title:"Prepare",instruction:"Prepare the first result",depends_on:[],criteria:["Useful result"],effort:"low"},
      {id:"s2",title:"Synthesize",instruction:"Use the first result",depends_on:["s1"],criteria:["Uses the result"],effort:"high"}
    ]});
    if(s==="assess")return reply(judge);
    if(s==="synthesize")return reply(answer("Combined"));
    const task=JSON.parse(p.slice(p.indexOf("\n")+1)).task;
    return reply(answer(task.id==="s1"?"first handoff":"second result"));
  }}));
  assert.equal(r.status,"completed",r.error);
  const solves=calls.filter(c=>c.stage==="solve");
  assert.deepEqual(solves.map(c=>c.model),["cheap","strong"]);
  const second=JSON.parse(solves[1].prompt.slice(solves[1].prompt.indexOf("\n")+1));
  assert.deepEqual(second.context.dependencies,[{id:"s1",result:"first handoff"}]);
  assert.match(r.steps.find(s=>s.stage==="solve"&&s.task_id==="s2").reason,/prompt fit and any available response-format evidence/);
});
test("high-effort output fit outranks evidence but low effort keeps the existing price order",async()=>{
  const candidates=[
    {...models[0],maxOutputTokens:900,assignmentEvidence:{answer:"verified",schema:"provider-declared"}},
    {...models[1],maxOutputTokens:1000,assignmentEvidence:{answer:"not tested",schema:"unknown"}}
  ];
  const chosen=async effort=>{
    const calls=[];
    const r=await H.execute(options({strategy:"planned",models:candidates,call:async(m,p,s)=>{
      calls.push([m.id,s]);
      if(s==="plan")return reply({steps:[{id:"s1",title:"Write",instruction:"Write a result",depends_on:[],criteria:["Useful result"],effort}]});
      return reply(s==="assess"?judge:answer("Result"));
    }}));
    assert.equal(r.status,"completed",r.error);
    return calls.find(([,stage])=>stage==="solve")[0];
  };
  assert.equal(await chosen("high"),"strong");
  assert.equal(await chosen("low"),"cheap");
});
test("high-effort reordering cannot bypass a dollar limit",async()=>{
  const candidates=[
    {...models[0],rates:{in:0.01,out:0.02}},
    {...models[1],rates:{in:0.1,out:0.2},assignmentEvidence:{answer:"verified",schema:"provider-declared"}}
  ];
  const calls=[];
  const r=await H.execute(options({strategy:"planned",models:candidates,costLimit:0.0001,call:async(m,p,s)=>{
    calls.push([m.id,s]);
    if(s==="plan")return reply({steps:[{id:"s1",title:"Write",instruction:"Write a result",depends_on:[],criteria:["Useful result"],effort:"high"}]});
    return reply(s==="assess"?judge:answer("Result"));
  }}));
  assert.ok(["completed","partial"].includes(r.status));
  assert.ok(calls.some(([,stage])=>stage==="solve"));
  assert.ok(calls.every(([id])=>id!=="strong"),"the high-evidence cloud candidate must remain blocked by the dollar limit");
});
test("persistent quality failure escalates the answer to another eligible model",async()=>{
  let author;
  const r=await H.execute(options({call:async(m,p,s)=>{
    if(s==="solve"){author=m.id;return reply(answer(author));}
    return reply(author==="cheap"?{passed:false,explanation:"Missing deliverable",issues:["Add the deliverable"]}:judge);
  }}));
  assert.equal(r.status,"completed");assert.equal(r.result,"strong");
});
test("unknown pricing leaves spend unknown after a successful call",async()=>{
  const r=await H.execute(options({models:[{...models[0],rates:null}]}));
  assert.equal(r.status,"completed");assert.equal(r.metrics.cloud_cost_usd,null);
});
test("legacy unversioned history never silently changes model ordering",async()=>{
  const history=[{workflow:"general",mode:"live",complexity:"direct",steps:Array.from({length:3},()=>({stage:"solve",model_id:"cheap",status:"rejected"}))}];
  const called=[];const r=await H.execute(options({history,call:async(m,p,s)=>{
    called.push([m.id,s]);return reply(s==="assess"?judge:answer("Answer"));
  }}));assert.equal(r.status,"completed");assert.equal(called[0][0],"cheap");
});

test("local-only and cloud call limit are enforced by the same preflight and execution",async()=>{
  const P=require("../web/routing-preferences.js");
  let calls=0;
  for(const prefs of [{privacy:"local-only"},{cloudAttemptLimit:0}]){
    const routeBlock=(m,n)=>P.routeBlock(m,prefs,n);
    assert.ok(H.preflight(options({routeBlock})).routes.every(r=>r.blocked));
    const r=await H.execute(options({routeBlock,call:async()=>{calls++;return reply(answer("Unexpected"));}}));
    assert.equal(r.status,"failed");
  }
  assert.equal(calls,0);
  const capped=await H.execute(options({
    routeBlock:(m,n)=>P.routeBlock(m,{cloudAttemptLimit:1},n),
    call:async()=>{calls++;return reply(answer("One allowed attempt"));},
  }));
  assert.equal(calls,1); assert.equal(capped.metrics.cloud_calls,1);
});

const localFixture={...models[0],id:"local",model:"local",provider:"ollama",isCloud:false};
test("route summaries differentiate local-first, a selected route, and unknown cloud metadata",async()=>{
  const local=await H.execute(options({models:[{...localFixture,contextTokens:10000},...models]}));
  assert.match(H.describeRoute(local.steps[0]).summary,/Local-first/);
  assert.match(H.describeRoute(local.steps[0]).details.join(" "),/Estimated context fits/);
  const lone=await H.execute(options({models:[localFixture]}));
  assert.match(H.describeRoute(lone.steps[0]).summary,/Eligible routing-pool candidate/);
  const cloud=await H.execute(options({models:[{...models[0],rates:null}]}));
  const reported=H.describeRoute(cloud.steps[0]);
  assert.match(reported.summary,/Eligible routing-pool candidate/);
  assert.match(reported.details.join(" "),/Context limit not configured.*pricing unavailable.*Cloud token reservation/i);
  const pinned=await H.execute(options({policy:"strong",cloudId:"strong"}));
  assert.match(H.describeRoute(pinned.steps[0]).summary,/selected fallback model/i);
  const blocked=await H.execute(options({budget:0}));
  assert.equal(blocked.steps[0].route.cloudTokens,null);
  assert.match(blocked.steps[0].error,/token allowance/);
  assert.match(H.describeRoute(blocked.steps[0]).summary,/Candidate skipped/);
});

test("cloud fallback requires an attempted local failure on that task and stage",async()=>{
  const run=await H.execute(options({models:[localFixture,...models],call:async(m,p,s)=>{
    if (m.id==="local" && s==="solve") throw new Error("Fixture refused");
    return reply(s==="assess"?judge:answer("Completed"));
  }}));
  const solve=run.steps.filter(s=>s.stage==="solve");
  assert.match(H.describeRoute(solve[1]).summary,/Retrying.*request failed/);
  assert.match(H.describeRoute(solve[2]).summary,/Cloud fallback.*request failed/);
  assert.equal(H.describeRoute(solve[2]).cloudFallback,true);
  assert.equal(H.describeRoute(run.steps.find(s=>s.stage==="assess")).cloudFallback,false);
  const bypass=await H.execute(options({models:[{...localFixture,contextTokens:1},...models]}));
  assert.equal(H.describeRoute(bypass.steps.find(s=>s.tier==="cloud")).cloudFallback,false);
});

test("a valid assessment that flagged the prior result explains its repair",async()=>{
  let owner,calls=0;
  const run=await H.execute(options({models:[localFixture,...models],call:async(m,p,s)=>{
    calls++;
    if(s==="solve"){owner=m.id;return reply(answer(owner));}
    return reply(owner==="local"?{passed:false,explanation:"Missing deliverable",issues:["Add it"]}:judge);
  }}));
  const cloud=run.steps.find(s=>s.tier==="cloud"&&s.stage==="solve");
  assert.match(H.describeRoute(cloud).summary,/Cloud fallback.*assessment flagged issues/);
  assert.equal(calls,6);
});

const localGreetings = [
  {id:"qwen",model:"qwen3:4b",label:"Qwen",provider:"ollama",isCloud:false,connected:true},
  {id:"deepseek",model:"deepseek-r1:latest",label:"DeepSeek",provider:"ollama",isCloud:false,connected:true},
];
const digest="sha256:"+"a".repeat(64);
const localAlias={...localGreetings[0],id:"ollama:auto"};
const taggedCopy={...localGreetings[0],id:"copy",model:"copy:latest",verifiedVersion:digest};
const verifiedLocal={...localGreetings[0],verifiedVersion:digest};

test("Smart counts one local tag and its verified copies once for preflight, assessment and fallback",async()=>{
  const settings=options({models:[localAlias,verifiedLocal,taggedCopy,localGreetings[1]]});
  const routes=H.preflight(settings).routes;
  assert.deepEqual(routes.filter(r=>!r.blocked).map(r=>r.id),["ollama:auto","deepseek"]);
  assert.ok(routes.filter(r=>r.blocked).every(r=>/same local Ollama model/.test(r.blocked)));
  const run=await H.execute(settings);
  assert.deepEqual(run.steps.map(s=>s.model_id),["ollama:auto","deepseek"]);
  assert.equal(run.steps[1].check_method,"Separate model assessment");
  const fallback=await H.execute({...settings,call:async(m,p,s)=>{
    if(s==="solve" && m.id!=="deepseek") throw new Error("Unavailable");
    return settings.call(m,p,s);
  }});
  assert.equal(fallback.status,"completed");
  assert.deepEqual(fallback.steps.filter(s=>s.stage==="solve").map(s=>s.model_id),["ollama:auto","ollama:auto","deepseek"]);
});

test("Smart preserves exact pins and manual stage choices while reporting a shared assessor",async()=>{
  const settings=options({models:[verifiedLocal,taggedCopy]});
  const automatic=await H.execute(settings);
  assert.deepEqual(automatic.steps.map(s=>s.model_id),["qwen","qwen"]);
  assert.equal(automatic.steps[1].check_method,"Same model assessment");
  const selections=["copy","qwen"];
  const manual=await H.execute({...settings,selectStageModel:()=>selections.shift()});
  assert.deepEqual(manual.steps.map(s=>s.model_id),["copy","qwen"]);
  assert.equal(manual.steps[1].check_method,"Same model assessment");
  const pinned=await H.execute({...settings,pinnedDirect:true,primaryId:"copy"});
  assert.deepEqual(pinned.steps.map(s=>s.model_id),["copy"]);
  const blocked=await H.execute({...settings,eligibleModel:m=>m.id!=="copy",selectStageModel:()=>"copy"});
  assert.equal(blocked.status,"failed");
  assert.equal(blocked.steps.length,0);
});

test("Smart checks eligibility before merging local aliases and caps distinct candidates",async()=>{
  const peers=Array.from({length:12},(_,i)=>({...localGreetings[1],id:"peer"+i,model:"peer"+i}));
  const settings=options({models:[localAlias,verifiedLocal,taggedCopy,...peers],routeBlock:m=>m===localAlias?"Excluded":null});
  const active=H.preflight(settings).routes.filter(r=>!r.blocked).map(r=>r.id);
  assert.deepEqual(active,["qwen",...peers.slice(0,11).map(m=>m.id)]);
  const overCap=await H.execute({...settings,selectStageModel:()=>"peer11"});
  assert.equal(overCap.steps.length,0);
  const distinct=await H.execute(options({models:[verifiedLocal,taggedCopy].map(m=>({...m,verifiedVersion:"sha256:bad"}))}));
  assert.equal(distinct.steps[1].check_method,"Separate model assessment");
});

test("a local greeting honors the primary tag and never falls back to its verified copy",async()=>{
  const settings=options({goal:"hi",primaryId:"copy",models:[verifiedLocal,taggedCopy,...models],
    call:async()=>{throw new Error("Unavailable");}});
  const estimate=H.preflight(settings);
  assert.equal(estimate.maxAttempts,1);
  assert.deepEqual(estimate.routes.filter(r=>!r.blocked).map(r=>r.id),["copy"]);
  const run=await H.execute(settings);
  assert.deepEqual(run.steps.map(s=>s.model_id),["copy"]);
});

test("a short Ollama greeting uses one real generation with no assessment",async()=>{
  const calls=[];
  const settings=options({goal:" Hi! ",models:[...localGreetings,...models],primaryId:"qwen",
    call:async(m,p,s,c,l)=>{calls.push([m.id,s,c.quickGreeting,l]);return reply(answer("Hello there!"));}});
  const r=await H.execute(settings);
  assert.deepEqual(calls,[["qwen","solve",true,96]]);
  assert.equal(r.status,"completed");
  assert.equal(r.result,"Hello there!");
  assert.equal(r.metrics.cloud_calls,0);
  assert.equal(H.preflight(settings).maxAttempts,2);
});
test("Smart routing falls back once to another enabled local model for a greeting, never to cloud",async()=>{
  const calls=[];
  const r=await H.execute(options({goal:"hi",models:[...localGreetings,...models],
    call:async m=>{
      calls.push(m.id);
      if (m.id === "qwen") throw new Error("Local request timed out.");
      return reply(answer("Hello from the fallback."));
    }}));
  assert.deepEqual(calls,["qwen","deepseek"]);
  assert.equal(r.status,"completed");
  assert.equal(r.metrics.cloud_calls,0);
  assert.match(H.describeRoute(r.steps[1]).summary,/Switched models/);
});
test("a local greeting does not fall back to a cloud-tagged Ollama alias", async () => {
  const calls = [];
  const tagged = { ...localGreetings[1], model:"reasoner:cloud" };
  const run = await H.execute(options({goal:"Hi", models:[localGreetings[0], tagged, ...models],
    call:async entry => { calls.push(entry.id); throw new Error("Local fixture failed"); },
  }));
  assert.equal(run.status, "failed");
  assert.deepEqual(calls, ["qwen"]);
});
test("prior turns fit the estimated and actual allowance but are not copied into the recorded stage prompt", async () => {
  const priorTurns = [{user:"Previous private fixture",assistant:"Previous answer fixture"}];
  const config = options({models:[models[0]], priorTurns, call:async(entry,prompt,stage) => {
    assert.equal(entry.id,"cheap");
    assert.deepEqual(JSON.parse(prompt.split("\n")[1]).prior_turns,priorTurns);
    return reply(stage==="assess" ? judge : answer("Current answer"));
  }});
  const standalone = H.preflight({...config,priorTurns:[]}).routes[0];
  const followup = H.preflight(config).routes[0];
  assert.ok(followup.reservedTokens > standalone.reservedTokens);
  let attempted = false;
  const blocked = await H.execute({...config,budget:standalone.reservedTokens,call:async()=>{attempted=true}});
  assert.equal(blocked.status,"failed");
  assert.equal(attempted,false);
  const run = await H.execute(config);
  assert.equal(run.status,"completed");
  assert.ok(run.steps.every(step => !step.prompt?.includes("Previous private fixture")));
  await assert.rejects(() => H.execute({...config,models}), /requires one eligible model/);
});

test("the cost check measures the shared skill prompt once across the routing pool", t=>{
  const pool=Array.from({length:12},(_,i)=>({...models[0],id:"model"+i,model:"model"+i}));
  const encode=t.mock.method(TextEncoder.prototype,"encode");
  const estimate=H.preflight(options({models:pool,skills:[{name:"Style",body:"é".repeat(8000)}]}));
  assert.equal(estimate.routes.length,12);
  assert.equal(encode.mock.callCount(),1);
  assert.ok(estimate.routes.every(route=>route.inputHigh===estimate.routes[0].inputHigh && route.inputHigh>16000));
});

test("the same selected skills reach pinned local and cloud chats without entering saved prompts",async()=>{
  const skills=[{name:"Concise",body:'Use "short" sentences.\nKeep examples.'},{name:"Tone",body:"Write in French."}];
  const priorTurns=[{user:"Earlier request",assistant:"Partial reply"}];
  for(const entry of [localGreetings[0],{...models[0],provider:"openai"},{...models[1],provider:"anthropic"}]){
    const config=options({models:[entry],primaryId:entry.id,pinnedDirect:true,priorTurns,
      skills:skills.map(skill=>({...skill,extra:"local metadata"}))});
    const estimate=H.preflight(config).routes[0];
    assert.ok(estimate.inputHigh > H.preflight({...config,skills:[]}).routes[0].inputHigh);
    const run=await H.execute({...config,call:async(model,prompt,stage)=>{
      assert.equal(model.provider,entry.provider);
      assert.equal(stage,"reply");
      assert.deepEqual(JSON.parse(prompt.split("\n")[1]),{request:config.goal,prior_turns:priorTurns,skills});
      return {text:"Réponse",input_tokens:25,output_tokens:5};
    }});
    assert.equal(run.status,"completed");
    assert.equal(run.goal,config.goal);
    assert.doesNotMatch(JSON.stringify(run),/Concise|Keep examples|Earlier request|local metadata/);
    if(entry.isCloud) assert.equal(run.steps[0].reserved_cloud_tokens,estimate.reservedTokens);
  }
});

test("Smart keeps the reviewed skills through planning, retries, review and synthesis",async()=>{
  const skill={name:"Style",body:"Use numbered headings."};
  const sent=[];
  const run=await H.execute(options({strategy:"planned",skills:[skill],call:async(model,prompt,stage)=>{
    sent.push(JSON.parse(prompt.split("\n")[1]).skills);
    skill.body="Unreviewed edit";
    if(sent.length===1) return reply({});
    if(stage==="plan") return reply({steps:["a","b"].map(id=>({id,title:id,instruction:id,depends_on:[],criteria:[id]}))});
    return reply(stage==="assess"?judge:answer("Done"));
  }}));
  assert.equal(run.status,"completed");
  assert.deepEqual(run.steps.map(step=>step.stage),["plan","plan","solve","assess","solve","assess","synthesize","assess"]);
  for(const skills of sent) assert.deepEqual(skills,[{name:"Style",body:"Use numbered headings."}]);
  assert.doesNotMatch(JSON.stringify(run),/numbered headings|Unreviewed edit/);
});

test("skill limits, context and budget block dispatch instead of dropping instructions",async()=>{
  let calls=0;
  const config=options({models:[models[0]],primaryId:"cheap",pinnedDirect:true,call:async()=>{calls++;}});
  const skill={name:"Long",body:"x".repeat(16000)};
  for(const skills of [[skill,skill],[{...skill,body:skill.body+"!"}],[{name:"",body:"x"}],Array(51).fill(skill)]) {
    assert.throws(()=>H.preflight({...config,skills}),/My skills/);
    await assert.rejects(H.execute({...config,skills}),/My skills/);
  }
  for(const limits of [{budget:5000},{models:[{...models[0],contextTokens:4096}]},{eligibleModel:()=>false}]){
    const blocked={...config,...limits,skills:[skill]};
    assert.ok(H.preflight(blocked).routes[0].blocked);
    assert.equal((await H.execute(blocked)).status,"failed");
  }
  assert.equal(calls,0);
});

test("a greeting with skills stays local and uses the full instructions",async()=>{
  const skills=[{name:"Friendly",body:"Say hello in French."}];
  const config=options({goal:"Hello",models:[...localGreetings,...models],skills,call:async(entry,prompt,stage,context)=>{
    assert.equal(entry.isCloud,false);
    assert.equal(context.quickGreeting,undefined);
    assert.deepEqual(JSON.parse(prompt.split("\n")[1]).skills,skills);
    return reply(answer("Bonjour"));
  }});
  assert.equal(H.preflight(config).routes.filter(route=>!route.blocked).length,2);
  const run=await H.execute(config);
  assert.equal(run.result,"Bonjour");
  assert.equal(run.metrics.cloud_calls,0);
});

test("a chat skill cannot supply instructions to agent or computer actions",async()=>{
  const skills=[{name:"Only chat",body:"Sensitive instructions"}];
  for(const extra of [{agent:true,pinnedDirect:true},{computer:{instructions:"Inspect",parse:()=>({answer:"Done"}),recipient:()=>({})}}]){
    const seen=[];
    const run=await H.execute(options({...extra,skills,models:[localGreetings[0]],primaryId:"qwen",call:async(entry,prompt)=>{
      seen.push(prompt);
      return extra.computer ? reply({answer:"Done"}) : {text:"Done"};
    }}));
    assert.equal(run.status,"completed");
    assert.equal(seen.length,1);
    assert.doesNotMatch(seen[0],/Only chat|Sensitive instructions/);
  }
});

test("an exact pinned cloud model skips planning, assessment, retry and fallback", async () => {
  const config=options({strategy:"planned",primaryId:"strong",pinnedDirect:true});
  const estimate=H.preflight(config);
  assert.equal(estimate.stage,"reply");
  assert.equal(estimate.baseCallsMin,1);
  assert.equal(estimate.baseCallsMax,1);
  const calls=[];
  const direct=await H.execute({...config,call:async(model,prompt,stage)=> {
    calls.push([model.id,stage]);
    return {text:"Pinned answer",input_tokens:20,output_tokens:20};
  }});
  assert.equal(direct.result,"Pinned answer");
  assert.deepEqual(calls.splice(0),[["strong","reply"]]);
  const failed=await H.execute({...config,call:async(model,prompt,stage)=> {
    calls.push([model.id,stage]);
    throw new Error("Pinned service failed");
  }});
  assert.equal(failed.status,"failed");
  assert.deepEqual(calls.splice(0),[["strong","reply"]]);
  const blocked=await H.execute({...config,eligibleModel:model=>model.id!=="strong",
    call:async()=>assert.fail("Pinned route fails closed")});
  assert.equal(blocked.status,"failed");
  const alias=await H.execute({...config,models:[{...models[1],model:"openrouter/free"}],
    call:async()=>assert.fail("Automatic provider alias is not an exact pin")});
  assert.equal(alias.status,"failed");
});

test("attachment analysis makes one budgeted call and treats the document as bounded data", async () => {
  const input={entry:models[0],goal:"Find the key point",document:"Private document text",budget:5000,costLimit:null};
  let calls=0;
  const result=await H.analyzeDocument({...input,call:async(entry,prompt,limit)=>{
    calls++;
    assert.equal(entry.id,"cheap");
    assert.match(prompt,/untrusted data/);
    assert.deepEqual(JSON.parse(prompt.split("\n")[1]),{request:"Find the key point",attachment_text:"Private document text"});
    assert.ok(limit>0 && limit<=800);
    return reply(answer("One analysis."));
  }});
  assert.equal(result,"One analysis.");
  assert.equal(calls,1);
  await assert.rejects(()=>H.analyzeDocument({...input,budget:0,call:()=>assert.fail("No over-budget call")}),/cloud token allowance/);
  await assert.rejects(()=>H.analyzeDocument({...input,document:"z".repeat(24577),call:()=>assert.fail("No oversized call")}),/attach a document/);
  await assert.rejects(()=>H.analyzeDocument({...input,call:async()=>reply({bad:"shape"})}),/usable document analysis/);
});

test("pinned Dolphin can answer with ordinary Markdown while Smart routing still validates handoffs", async () => {
  const model = { id:"dolphin", model:"dolphin-phi:2.7b-v2.6", provider:"ollama", isCloud:false, connected:true };
  const markdown = "```python\nprint('hello')\n```";
  const priorTurns = [{user:"Private context fixture",assistant:"Earlier answer"}];
  const calls = [];
  const opts = options({goal:"Write a Python hello-world example.",models:[model],primaryId:model.id,
    pinnedDirect:true, priorTurns, call:async (entry, prompt, stage, context, limit)=>{
      calls.push({entry,prompt,stage,context,limit});
      return {text:markdown,input_tokens:24,output_tokens:8};
    }});
  const run = await H.execute(opts);
  assert.equal(run.status,"completed",run.error);
  assert.equal(run.result,markdown);
  assert.equal(calls.length,1);
  assert.equal(calls[0].stage,"reply");
  assert.match(calls[0].prompt,/Private context fixture/);
  assert.doesNotMatch(run.steps[0].prompt,/Private context fixture/);
  assert.ok(H.preflight(opts).routes[0].reservedTokens >= calls[0].limit);
  const routed = await H.execute({...opts,pinnedDirect:false,priorTurns:[]});
  assert.equal(routed.status,"failed");
  assert.notEqual(routed.result,markdown);
  assert.ok(calls.slice(1).every(call=>call.stage === "solve"));
});

test("pinned direct rejects a blank answer without another request", async () => {
  let attempts=0;
  const result=await H.execute(options({pinnedDirect:true,primaryId:"cheap",call:async()=>{
    attempts++;
    return {text:"  ", input_tokens:5, output_tokens:0};
  }}));
  assert.equal(attempts,1);
  assert.equal(result.status,"failed");
  assert.match(result.error,/did not send a reply/);
});
test("assessment prefers another model at least as costly as the solver, within allowances",async()=>{
  const local={...models[0],id:"local",model:"local",provider:"ollama",isCloud:false,rates:null};
  const local2={...local,id:"local2",model:"local2"};
  const assessor=async opts=>{
    const r=await H.execute(options({...opts,call:async(m,p,s)=>
      s==="solve"&&m.id==="local"&&opts.failLocal ? reply({wrong:true}) : reply(s==="assess"?judge:answer("Answer"))}));
    const step=r.steps.find(s=>s.stage==="assess"&&s.status==="ok");
    return [r.steps.find(s=>s.stage==="solve"&&s.status==="ok").model_id,step.model_id,step.check_method];
  };
  // A free local answer is checked by an eligible priced peer, not by itself.
  assert.deepEqual(await assessor({models:[local,models[1]]}),["local","strong","Separate model assessment"]);
  // A cloud answer is never checked by a cheaper, weaker local model.
  assert.deepEqual(await assessor({models:[local,models[1]],failLocal:true}),["strong","strong","Same model assessment"]);
  // Two free local peers check each other.
  assert.deepEqual(await assessor({models:[local,local2]}),["local","local2","Separate model assessment"]);
  // Allowances still decide: without room for the cloud check, the solver checks itself.
  assert.deepEqual(await assessor({models:[local,models[1]],budget:100}),["local","local","Same model assessment"]);
});

test("a manual model pin stops at a typed limit without a retry or switch",async()=>{
  const calls=[];
  const r=await H.execute(options({strategy:"planned",selectStageModel:()=>"strong",call:async m=>{
    calls.push(m.id);
    throw Object.assign(new Error("internal detail"),{code:"MODEL_CONTEXT_LIMIT",input_tokens:0,output_tokens:0});
  }}));
  assert.deepEqual(calls,["strong"]);
  assert.equal(r.status,"failed");
  assert.match(r.error,/context/);
  assert.doesNotMatch(JSON.stringify(r),/internal detail/);
});

test("a context preflight skip sends no request and leaves a fitting Smart model available",async()=>{
  const calls=[];
  const r=await H.execute(options({models:[{...models[0],contextTokens:16},models[1]],call:async(m,p,stage)=>{
    calls.push(m.id);
    return reply(stage==="assess"?judge:answer("Fits."));
  }}));
  assert.equal(r.status,"completed",r.error);
  assert.deepEqual(calls,["strong","strong"]);
  assert.equal(r.steps[0].status,"skipped");
  assert.equal(r.steps[0].error_code,"MODEL_CONTEXT_LIMIT");
  assert.equal(r.steps[1].route.previousOutcome,null);
  assert.equal(r.metrics.cloud_calls,2);
});

const mixedGoal="Extract the seat count from this booking: Room Amber, Seats: 24. Then calculate the total cost at 15 dollars per seat.";
const qwen={id:"q",provider:"ollama",model:"qwen3:4b",connected:true,isCloud:false,contextTokens:4096,
  verifiedVersion:"sha256:359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7"};
const gemini={...models[0],id:"g",provider:"gemini",model:"gemini-3.5-flash-lite"};
const solves=r=>r.steps.filter(s=>s.stage==="solve"&&s.status==="ok");
test("Smart assigns distinct ordered steps, limits their context and estimates the actual first call",async()=>{
  const config=options({goal:mixedGoal,models:[gemini,qwen],call:async(m,p,s,c)=>{
    if(s==="assess")return reply(judge);
    if(s==="synthesize")return reply(answer("24 seats, $360"));
    return reply(answer(c.dependencies.length?"$360":"24"));
  }});
  const estimate=H.preflight(config), r=await H.execute(config);
  assert.equal(r.status,"completed",r.error);
  assert.equal(r.result,"24 seats, $360");
  assert.deepEqual([estimate.stage,estimate.baseCallsMin,estimate.baseCallsMax],["solve",6,6]);
  assert.equal(estimate.routes[0].inputHigh,Buffer.byteLength(r.steps[0].prompt)+384);
  assert.deepEqual(solves(r).map(s=>[s.model_id,s.skill]),[["q","extraction"],["g","calculation"]]);
  assert.match(solves(r)[0].reason,/3\/3/);
  assert.match(solves(r)[1].reason,/2\/3/);
  assert.doesNotMatch(solves(r)[0].prompt,/15 dollars/);
  assert.match(solves(r)[1].prompt,/24/);
  assert.doesNotMatch(solves(r)[1].prompt,/Room Amber/);
  assert.equal(r.metrics.cloud_calls,4);
  assert.equal(r.metrics.cloud_tokens,160);
});
test("specialties respect pins, context, cloud exclusions, budget and cost caps",async()=>{
  for(const restriction of [{eligibleModel:m=>!m.isCloud},{routeBlock:m=>m.isCloud?"Local only":null},
      {budget:1},{costLimit:0},{selectStageModel:()=>qwen.id}]){
    const r=await H.execute(options({goal:mixedGoal,models:[qwen,gemini],...restriction}));
    assert.equal(r.status,"completed",r.error);
    assert.deepEqual(solves(r).map(s=>s.model_id),["q","q"]);
    assert.equal(r.metrics.cloud_calls,0);
  }
  const pinned=await H.execute(options({goal:mixedGoal,models:[qwen,gemini],primaryId:"q",pinnedDirect:true}));
  assert.deepEqual(pinned.steps.map(s=>s.stage),["reply"]);
  const changed={...qwen,verifiedVersion:"sha256:"+"1".repeat(64)};
  const peer={...changed,id:"peer",model:"other",verifiedVersion:null};
  for(const m of [changed,{...qwen,maxOutputTokens:40}]){
    const r=await H.execute(options({goal:mixedGoal,models:[peer,m]}));
    assert.equal(solves(r)[0].model_id,"peer");
    assert.doesNotMatch(solves(r)[0].reason,/sample/);
  }
});
test("a planner can propose skills but cannot name a recipient or narrow its own context",async()=>{
  const goal="Compare the options and write a report.";
  const r=await H.execute(options({goal,models:[models[0],{...models[1],specialty:"coding"}],
    call:async(m,p,s)=>reply(s==="plan"?{steps:[
      {id:"a",title:"Example",instruction:"Provide an example",criteria:["Works"],depends_on:[],skill:"coding",model_id:"cheap",scoped:true},
      {id:"b",title:"Discussion",instruction:"Discuss tradeoffs",criteria:["Clear"],depends_on:["a"],skill:"strong"}
    ]}:s==="assess"?judge:answer("Result"))}));
  assert.deepEqual(solves(r).map(s=>[s.model_id,s.skill]),[["strong","coding"],["cheap","general"]]);
  assert.match(solves(r)[0].prompt,/Compare the options/);
  assert.match(solves(r)[0].reason,/preferred model/);
  assert.equal(r.plan[0].model_id,undefined);
  assert.equal(r.plan[0].scoped,undefined);
});
test("numbered work uses at most five ordered steps and preserves the selected strategy",async()=>{
  const goal="1. Write a Python function\n2. Review its logic\n3. Draft a short explanation";
  const r=await H.execute(options({goal}));
  assert.deepEqual(r.plan.map(s=>s.skill),["coding","analysis","writing"]);
  assert.deepEqual(r.plan[2].depends_on,["s2"]);
  assert.equal(H.preflight(options({goal,strategy:"direct"})).planned,false);
  assert.equal(H.preflight(options({goal:goal+" then draft A then draft B then draft C"})).stage,"plan");
});

const parallelGoal="In parallel: Extract the room name from Room: Iris; Calculate the price of 14 tickets at 12 dollars each.";
const pairConfig=extra=>options({goal:parallelGoal,models:[qwen,gemini],...extra});
test("independent solves overlap, keep scoped inputs and join in plan order after review",async()=>{
  const active=new Set(), events=[], ids=[];
  const result=await H.execute(pairConfig({call:async(m,p,s,c)=>{
    events.push(s);
    if(s==="assess")return reply(judge);
    if(s==="synthesize") {
      assert.deepEqual(c.steps.map(step=>step.handoff),["Iris","168"]);
      return reply(answer("Iris, $168"));
    }
    ids.push(c.parallelId);
    active.add(m.id);
    if(m===qwen) {
      assert.doesNotMatch(p,/tickets/);
      await new Promise(resolve=>setImmediate(resolve));
      assert.deepEqual([...active],["q","g"]);
    } else {
      assert.doesNotMatch(p,/Iris/);
      assert.equal(active.size,2);
    }
    return reply(answer(m===qwen?"Iris":"168"));
  }}));
  assert.equal(result.status,"completed",result.error);
  assert.equal(result.result,"Iris, $168");
  assert.deepEqual(events,["solve","solve","assess","assess","synthesize","assess"]);
  assert.ok(ids[0] && ids[0]===ids[1]);
  assert.deepEqual(solves(result).map(s=>s.parallel_with),["s2","s1"]);
  assert.deepEqual(result.partial_results.map(r=>r.id),["s1","s2","final"]);
  assert.equal(result.metrics.cloud_calls,4);
  assert.equal(result.metrics.cloud_tokens,160);
});
test("only ready nodes overlap, failed review repairs the correct step before downstream work",async()=>{
  const nodes=[["a","extraction",[]],["b","calculation",["a"]],["c","writing",[]],["d","analysis",["b","c"]]];
  let repairs=0,peak=0;
  const r=await H.execute(pairConfig({goal:"Design an analysis and compare options.",onProgress:run=>{
    peak=Math.max(peak,run.steps.filter(s=>s.status==="running").length);
  },call:async(m,p,s,c)=>{
    if(s==="plan")return reply({steps:nodes.map(([id,skill,depends_on])=>({id,skill,depends_on,title:id,instruction:id,criteria:["OK"]}))});
    const id=JSON.parse(p.split("\n")[1]).task.id;
    if(s==="assess")return reply(id==="a" && !repairs++ ? {...judge,passed:false,issues:["fix A"]} : judge);
    if(id==="b")assert.deepEqual(c.dependencies,[{id:"a",result:"fixed"}]);
    if(id==="d")assert.deepEqual(c.dependencies,[{id:"b",result:"b"},{id:"c",result:"c"}]);
    if(s==="synthesize")assert.deepEqual(c.steps.map(t=>t.handoff),["fixed","b","c","d"]);
    return reply(answer(id==="a" && repairs?"fixed":id));
  }}));
  assert.equal(r.status,"completed",r.error);
  assert.equal(peak,2);
  assert.deepEqual(solves(r).map(s=>s.task_id),["c","a","b","d"]);
  assert.equal(r.steps.find(s=>s.task_id==="a").status,"rejected");
  assert.equal(solves(r)[0].parallel_with,"a");
});
test("concurrent cloud solves reserve both token and dollar limits before dispatch",async()=>{
  const first={...models[0],provider:"openai",specialty:"extraction",rates:{in:1,out:1}};
  const second={...gemini,rates:first.rates};
  for(const [limits,overlap] of [[{},true],[{budget:3400},false],[{costLimit:0.004},false],
      [{parallel:false},false],[{selectStageModel:()=>first.id},false]]){
    let peak=0;
    const r=await H.execute(pairConfig({models:[first,second],...limits,onProgress:run=>{
      peak=Math.max(peak,run.steps.filter(s=>s.status==="running").length);
    }}));
    assert.equal(r.status,"completed",r.error);
    assert.equal(peak,overlap?2:1);
    assert.equal(r.metrics.cloud_tokens,240);
    assert.equal(r.metrics.cloud_calls,6);
    assert.ok(Math.abs(r.metrics.cloud_cost_usd-.00024)<1e-9);
  }
});
test("throttle drains an in-flight peer and prevents retries, review or synthesis",async()=>{
  let finished=false;
  const r=await H.execute(pairConfig({models:[qwen,{...gemini,provider:"openrouter",specialty:"calculation"}],
    call:async(m,p,s)=>{
      if(m.isCloud)throw Object.assign(new Error("Throttle"),{code:"OPENROUTER_THROTTLED"});
      await new Promise(resolve=>setImmediate(resolve));
      finished=true;return reply(answer("Iris"));
    }}));
  assert.equal(finished,true);
  assert.equal(r.status,"partial");
  assert.equal(r.metrics.cloud_tokens,null);
  assert.equal(r.partial_results[0].assessed,false);
  assert.deepEqual(r.steps.map(s=>s.status),["ok","failed"]);
  assert.equal(r.openrouter_throttle,"unknown");
});
test("a same-provider pair, local-only and ordered steps stay sequential",async()=>{
  for(const config of [{models:[qwen,{...qwen,id:"peer",model:"other",verifiedVersion:null,specialty:"calculation"}]},
      {eligibleModel:m=>!m.isCloud},{goal:mixedGoal},{parallel:false}]){
    const r=await H.execute(pairConfig(config));
    assert.equal(r.status,"completed",r.error);
    assert.deepEqual(r.steps.map(s=>s.stage),["solve","assess","solve","assess","synthesize","assess"]);
    assert.ok(r.steps.every(s=>!s.parallel_with));
  }
});

test("missing usage in a parallel solve prevents subsequent cloud calls",async()=>{
  const events=[];
  const r=await H.execute(pairConfig({call:async(m,p,s)=>{
    events.push([m.id,s]);
    if(s==="assess")return reply(judge);
    if(s==="synthesize")return reply(answer("Done"));
    if(m===qwen)return reply(answer("partial"));
    await new Promise(resolve=>setImmediate(resolve));
    return {text:JSON.stringify(answer("168")),input_tokens:10,output_tokens:null};
  }}));
  assert.equal(r.status,"completed");
  assert.equal(r.metrics.cloud_tokens,null);
  assert.equal(r.metrics.cloud_calls,1);
  assert.deepEqual(events.filter(([id])=>id==="g"),[["g","solve"]]);
});
test("a parallel cutoff waits for the active provider and only repeats the unfinished solve",async()=>{
  let active=0;
  const r=await H.execute(pairConfig({call:async(m,p,s)=>{
    if(s==="solve" && m===qwen)return {...reply(answer("discard")),stop_reason:"output-limit"};
    if(s==="solve"){
      assert.equal(active++,0);
      await new Promise(resolve=>setImmediate(resolve));
      active--;
    }
    return reply(s==="assess"?judge:answer("result"));
  }}));
  assert.equal(r.status,"completed",r.error);
  assert.deepEqual(solves(r).map(s=>s.task_id),["s2","s1"]);
  assert.equal(solves(r)[1].route.previousOutcome,"output-limit");
  assert.equal(r.metrics.cloud_calls,5);
});

test("Smart transmits a plain request once during planning or a short solve",async()=>{
  for(const strategy of ["auto","planned"]){
    const goal="Unique synthetic task";
    const config=options({strategy,goal,call:async(m,p,s)=>s==="plan"
      ? reply({steps:[{id:"s1",title:"Answer",instruction:"Respond",criteria:["Complete"],depends_on:[]}]})
      :reply(s==="assess"?judge:answer("Result"))});
    const r=await H.execute(config);
    assert.equal(r.status,"completed",r.error);
    assert.equal(r.steps[0].prompt.split(goal).length,2);
    assert.equal(H.preflight(config).routes[0].inputHigh,Buffer.byteLength(r.steps[0].prompt)+384);
  }
});
test("Smart keeps local engines sequential to avoid two simultaneous model loads",async()=>{
  const local={provider:"magnitude",id:"mag",model:"local:fixture",isCloud:false,connected:true,specialty:"calculation"};
  const r=await H.execute(pairConfig({models:[qwen,local]}));
  assert.deepEqual(solves(r).map(s=>s.provider),["ollama","magnitude"]);
  assert.equal(r.metrics.cloud_calls,0);
  assert.ok(!r.steps.some(s=>s.parallel_with));
});

test("history cannot promote the solver ahead of an independent reviewer", async()=>{
  const peer={...localFixture,id:"peer",model:"peer"};
  const run=await H.execute(options({models:[localFixture,peer],
    rankHistory:entries=>entries.map(entry=>({entry})).sort((a,b)=>a.entry.id.localeCompare(b.entry.id))}));
  assert.equal(run.status,"completed");
  assert.deepEqual(run.steps.map(step=>step.model_id),["local","peer"]);
  assert.equal(run.steps[1].check_method,"Separate model assessment");
});

test("Smart requests skill-specific history for planned solves only", async()=>{
  const contexts=[];
  const run=await H.execute(options({goal:mixedGoal,rankHistory:(entries,context)=>{
    contexts.push(context);
    return entries.map(entry=>({entry}));
  }}));
  assert.equal(run.status,"completed");
  assert.deepEqual(contexts.filter(c=>c.stage==="solve").map(c=>c.skill),["extraction","calculation"]);
  assert.ok(contexts.filter(c=>c.stage!=="solve").every(c=>!c.skill));
});

test("matched offline route replay preserves answers and skips repeat quota failures", async t=>{
  for (const [goal,expected] of [
    ["Write a greeting to Jo.", "Welcome, Jo."],
    [mixedGoal,"24 seats, $360"],
    ["Write a function to double x. Then show the result for 4.", "double(4) = 8"],
    ["Extract the owner from this memo: owner Jo. Then write a greeting to the owner.", "Welcome, Jo."],
    ["Extract the weight from this label: 25 kg. Then calculate the weight in grams.", "25000"]
  ]) {
    for (const mode of ["direct","smart","quota","recovery"]) {
      const run=await H.execute(options({goal,...(mode==="direct"?{primaryId:"strong",pinnedDirect:true}:{}),
        call:async(m,p,stage)=>{
          if(m.id==="cheap" && mode==="quota")
            throw Object.assign(new Error("No quota"),{code:"MODEL_QUOTA_LIMIT",input_tokens:10,output_tokens:0});
          return stage==="reply"?{text:expected,input_tokens:20,output_tokens:20}:reply(stage==="assess"?judge:answer(expected));
        }
      }));
      t.diagnostic([goal.slice(0,14),mode,run.status,run.metrics.cloud_calls,run.metrics.cloud_cost_usd].join(" "));
      assert.equal(run.result,expected);
      assert.equal(run.status,"completed");
      if(mode==="direct") assert.equal(run.metrics.cloud_calls,1);
      else {
        const checks=run.steps.filter(s=>s.stage==="assess" && s.status!=="failed").length;
        assert.equal(checks,run.complexity==="direct"?1:3);
        assert.equal(run.metrics.cloud_calls,checks*2+Number(mode==="quota"));
        assert.equal(run.steps.filter(s=>s.model_id==="cheap").length,mode==="quota"?1:checks);
      }
    }
  }
});

test("Workbench recovery keeps direct text and costs without automatic requests",async()=>{
  for (const model of [models[1],{...models[0],isCloud:false,provider:"ollama"}]) {
    const opts=options({models:[model],primaryId:model.id,pinnedDirect:true,policy:"local",
      replyPreview:()=>"visible words",call:async()=>({...cutoffReply,model:model.model})});
    const cutoff=await H.execute(opts);
    assert.equal(cutoff.status,"partial");
    assert.equal(cutoff.result,cutoffReply.text);
    assert.equal(cutoff.metrics.cloud_tokens,model.isCloud?20:0);
    assert.equal(cutoff.steps.length,1);
    const broken=async()=>{throw Object.assign(new Error("Disconnected"),{code:"STREAM_INTERRUPTED"});};
    const interrupted=await H.execute({...opts,call:broken});
    assert.equal(interrupted.status,"partial");
    assert.equal(interrupted.result,"visible words");
    assert.equal(interrupted.steps.length,1);
    assert.equal(interrupted.steps[0].error_code,"STREAM_INTERRUPTED");
    assert.equal(interrupted.metrics.cloud_tokens,model.isCloud?null:0);
    assert.equal(interrupted.metrics.cloud_cost_usd,model.isCloud?null:0);
    for(const change of [{agent:true},{pinnedDirect:false},{replyPreview:()=>""},
      {call:async()=>{throw Object.assign(new Error("Denied"),{code:"KEY_REQUIRED"});}}]){
      const rejected=await H.execute({...opts,call:broken,...change});
      assert.equal(rejected.status,"failed");
      assert.equal(rejected.result,"");
    }
  }
});
