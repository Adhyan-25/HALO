const test=require("node:test"), assert=require("node:assert/strict");
const H=require("../web/model-history.js");
test("history preserves snapshots after outage and treats missing models as unconfirmed",()=>{
  const data=new Map(), storage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)};
  const h=H.create({storage,clock:()=>100000});
  const m=(id,price,availability="listed")=>({model:id,createdAt:100,prices:{prompt:price},availability});
  const snap=(at,...models)=>({status:"fresh",fetchedAt:at,models});
  assert.ok(h.observe(snap(1000,m("org/a",0),m("org/b",2))));
  assert.equal(h.observe({status:"stale",failed:true}),false);
  assert.equal(h.current().count,1);
  assert.equal(h.current().status,"unavailable");
  assert.ok(h.observe(snap(2000,m("org/a",1))));
  assert.deepEqual(h.current().events.map(e=>e.kind),["price","unconfirmed"]);
  assert.ok(h.observe(snap(3000,m("org/a",null),m("org/b",null,"delisted"))));
  assert.equal(h.current().events[1].kind,"delisted");
  assert.equal(h.current().events[0].rate,null);
  for(let i=4;i<14;i++) h.observe(snap(i*1000,m("org/a",i)));
  assert.equal(h.current().count,8);
  assert.deepEqual(H.create({storage,clock:()=>100000}).current().events,h.current().events);
});

test("distinguishes a model returning after an omission from a first observation",()=>{
  const h=H.create({clock:()=>100000});
  const m=id=>({model:id,prices:{prompt:1}});
  const snap=(at,...models)=>({status:"fresh",fetchedAt:at,models});
  assert.ok(h.observe(snap(1000,m("org/returning"),m("org/stable"))));
  assert.ok(h.observe(snap(2000,m("org/stable"))));
  assert.ok(h.observe(snap(3000,m("org/stable"))));
  assert.ok(h.observe(snap(4000,m("org/returning"),m("org/new"),m("org/stable"))));
  assert.deepEqual(h.current().events.map(({kind,id,at})=>[kind,id,at]),[
    ["returned","org/returning",4000],["listed","org/new",4000],["unconfirmed","org/returning",2000],
  ]);
});
