const test = require('node:test');
const assert = require('node:assert/strict');
const H = require('../web/routing-preferences.js');
test('hard constraints fail closed for cloud, unknown capabilities, and every cloud attempt', () => {
  const local = {isCloud:false, adapterModalities:['text']};
  const cloud = {isCloud:true, adapterModalities:['text']};
  assert.equal(H.routeBlock(local, {privacy:'local-only'}), null);
  assert.match(H.routeBlock(cloud, {privacy:'local-only'}), /local-only/i);
  assert.match(H.routeBlock(cloud, {modality:'image'}), /explicitly known/i);
  assert.match(H.routeBlock(cloud, {cloudAttemptLimit:2}, 2), /attempt limit/i);
  assert.equal(H.routeBlock(cloud, {cloudAttemptLimit:2}, 1), null);
  assert.equal(H.routeBlock(local, {cloudAttemptLimit:0}, 20), null);
  assert.match(H.routeBlock(cloud, {effort:'high'}), /effort/i);
  assert.equal(H.routeBlock({...cloud, adapterEfforts:['high']}, {effort:'high'}), null);
});
test('learning is opt-in, version/stage/policy specific, and excludes non-live or duplicate samples', () => {
  const model = {id:'fixture',verifiedVersion:'2026-11-03'};
  const context = {stage:'solve',policy:'adaptive',effort:'default',modality:'text',complexity:'direct'};
  const result = n => ({...context,mode:'live',workflow:'general',status:n<5?'ok':'failed',
    latency:100+n, runId:'run-'+n, modelId:model.id, version:model.verifiedVersion});
  const samples = Array.from({length:6}, (_,i)=>result(i));
  const records = [...samples, ...samples, {...result(7), mode:'demo'}, {...result(8), version:'2026-11-02'}];
  assert.equal(H.summarize(model, context, records, {}), null);
  assert.equal(H.summarize(model, {...context,stage:'assess'}, records, {learn:true}), null);
  assert.equal(H.summarize({...model,verifiedVersion:undefined}, context, records, {learn:true}), null);
  assert.equal(H.summarize(model, context, records.slice(0,4), {learn:true}), null);
  const stat = H.summarize(model, context, records, {learn:true});
  assert.equal(stat.samples, 6);
  assert.equal(stat.passed, 5);
  assert.equal(stat.medianMs, 102.5);
});
test('no order changes across cost, cloud/local, or unverified/missing comparable history', () => {
  const context = {stage:'solve',policy:'adaptive',effort:'default',modality:'text',complexity:'direct'};
  const a = {id:'a',isCloud:false,verifiedVersion:'a.1'};
  const b = {id:'b',isCloud:false,verifiedVersion:'b.1'};
  const c = {id:'c',isCloud:true,verifiedVersion:'c.1'};
  const samples = [a,b,c].flatMap(model=>Array.from({length:6},(_,i)=>({...context,mode:'live',workflow:'general',
    status:model.id==='a'&&i>1?'failed':'ok',runId:model.id+i,latency:50+i,modelId:model.id,version:model.verifiedVersion})));
  assert.deepEqual(H.rankWithHistory([a,b,c], context, samples, {}, () => 0).map(x=>x.entry.id), ['a','b','c']);
  const learned = H.rankWithHistory([a,b,c], context, samples, {learn:true},()=>0);
  assert.deepEqual(learned.map(x=>x.entry.id), ['b','a','c']);
  assert.match(learned[0].reason, /successful stages/i);
  assert.deepEqual(H.rankWithHistory([a,b,c], context, samples,{learn:true},e=>e.id==='a'?0:1).map(x=>x.entry.id),['a','b','c']);
});
test('storage reset deletes metrics, opt-out does not retain or capture samples', () => {
  const data = new Map();
  const storage = {getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)};
  const instance = H.create(storage);
  const live = {stage:'solve',policy:'adaptive',effort:'default',modality:'text',complexity:'direct',mode:'live',
    workflow:'general',status:'ok',runId:'x',modelId:'one',version:'one.1',latency:10};
  instance.record(live);
  assert.equal(instance.samples().length,0);
  instance.save({learn:true});
  instance.record(live);
  assert.equal(instance.samples().length,1);
  instance.reset();
  assert.equal(instance.samples().length,0);
  instance.record(live);
  instance.save({learn:false});
  assert.equal(instance.samples().length,0);
});

test('the settings UI still applies local-only when the quota field is invalid', () => {
  const make = tag => ({
    tag, children:[], callbacks:{},
    append(...nodes) { this.children.push(...nodes); },
    setAttribute() {},
    addEventListener(type,cb) { this.callbacks[type]=cb; },
    replaceChildren(...nodes) { this.children=nodes; },
    checkValidity() { return this.value === "" || Number.isInteger(this.valueAsNumber); }
  });
  const root = make("div");
  root.ownerDocument = {createElement:make};
  const store = H.create(null);
  H.mount(root,store);
  const privacy = root.children[0].children[0];
  const attempts = root.children[1].children[0];
  attempts.value="1.5";
  attempts.valueAsNumber=1.5;
  privacy.value="local-only";
  privacy.callbacks.change();
  assert.equal(store.get().privacy,"local-only");
  assert.equal(store.get().cloudAttemptLimit,0);
  assert.match(root.children.at(-1).textContent,/paused/i);
  attempts.value="";
  attempts.callbacks.change();
  assert.equal(store.get().cloudAttemptLimit,null);
});
test('only exact local verified versions are recorded and retries form one conservative sample', () => {
  const version = 'sha256:' + 'a'.repeat(64);
  const local = {provider:'ollama',tier:'local',model:'tiny:latest',requested_model:'tiny:latest',
    stage:'solve',status:'ok',model_version:version,verified_inference_ms:40};
  const cloud = {...local,provider:'gemini',tier:'cloud'};
  const run = {mode:'live',workflow:'general',status:'completed',id:'run1',complexity:'direct',policy:'adaptive',
    steps:[local, {...local,status:'rejected'}, cloud, {...local,status:'skipped'}]};
  const prefs = {learn:true,effort:'default',modality:'text'};
  const [sample] = H.observations(run,prefs);
  assert.equal(H.observations(run,prefs).length,1);
  assert.equal(sample.modelId,'ollama:tiny:latest');
  assert.equal(sample.status,'rejected');
  assert.equal(sample.latency,80);
  assert.deepEqual(H.observations({...run,steps:[local,{...local,model_version:undefined}]},prefs),[]);
  assert.deepEqual(H.observations({...run,steps:[local,{...local,model_version:'sha256:'+'b'.repeat(64)}]},prefs),[]);
  assert.deepEqual(H.observations({...run,steps:[cloud]},prefs),[]);
  assert.deepEqual(H.observations({...run,mode:'synthetic'},prefs),[]);
  assert.deepEqual(H.observations(run,{learn:false}),[]);
});

test('planned evidence separates skills across retries, storage and ranking', () => {
  const storage=new Map();
  const backend={getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)};
  const store=H.create(backend);
  const prefs=store.save({learn:true});
  const version='sha256:'+'a'.repeat(64);
  const peers=['writer','coder'].map(name=>({id:'ollama:'+name,isCloud:false,verifiedVersion:version}));
  const context={stage:'solve',policy:'adaptive',complexity:'planned',modality:'text',effort:'default'};
  const step=(model,skill,ms)=>({model,skill,provider:'ollama',tier:'local',stage:'solve',status:'ok',
    verified_inference_ms:ms,model_version:version,prompt:'private request'});
  const rank=skill=>H.rankWithHistory(peers,{...context,skill},H.create(backend).samples(),prefs,()=>0);
  for(let i=0;i<5;i++) {
    const run={id:'r'+i,mode:'live',workflow:'general',status:'completed',policy:'adaptive',complexity:'planned',
      steps:[step('coder','writing',600),step('writer','writing',10),step('coder','coding',20),
        step('coder','coding',30),step('writer','coding',100)]};
    for(const sample of H.observations(run,prefs)) {store.record(sample);store.record(sample);}
    if(i===3) assert.equal(rank('coding')[0].stat,null);
  }
  assert.equal(rank('coding')[0].entry.id,'ollama:coder');
  assert.equal(rank('coding')[0].stat.medianMs,50);
  assert.equal(rank('writing')[0].entry.id,'ollama:writer');
  assert.equal(rank('analysis')[0].stat,null);
  const legacy=store.samples().map(({skill,...sample})=>sample);
  assert.equal(H.summarize(peers[0],{...context,skill:'coding'},legacy,prefs),null);
  store.record({...store.samples()[0],skill:'private request'});
  assert.equal(store.samples().length,20);
  assert.ok(!JSON.stringify([...storage]).includes('private request'));
  store.save({learn:false});
  assert.equal(H.create(backend).samples().length,0);
});

test('valid negative reviews count as completed reviews, malformed replies still fail', () => {
  const version='sha256:'+'c'.repeat(64);
  const prefs=H.clean({learn:true});
  const review={provider:'ollama',tier:'local',model:'critic',stage:'assess',status:'rejected',
    model_version:version,verified_inference_ms:20,assessment:{passed:false,issues:['private finding']}};
  const run={id:'r',mode:'live',workflow:'general',policy:'adaptive',complexity:'direct',status:'completed'};
  const observe=steps=>H.observations({...run,steps},prefs)[0];
  const valid=observe([review]);
  assert.equal(valid.status,'ok');
  assert.equal(observe([{...review,assessment:undefined},review]).status,'rejected');
  assert.equal(observe([{...review,stage:'solve',rejection_kind:'assessment'}]).status,'rejected');
  const store=H.create(null);
  store.save(prefs);
  store.record(valid);
  store.record({...valid,runId:'old',reviewFormat:undefined,status:'rejected'});
  assert.equal(store.samples().length,1);
  assert.ok(!JSON.stringify(store.samples()).includes('private finding'));
});
