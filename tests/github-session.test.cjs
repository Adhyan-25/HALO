const test = require("node:test");
const assert = require("node:assert/strict");

test("GitHub device credentials stay sealed and requests are scoped",async t=>{
  const {default:handler}=await import("../api/github.mjs");
  const origin="https://halo.test";
  Object.assign(process.env,{HALO_AUTH_ORIGINS:origin,HALO_VAULT_KEYS:JSON.stringify({1:Buffer.alloc(32).toString("base64")}),
    HALO_VAULT_ACTIVE_VERSION:"1",HALO_GITHUB_CLIENT_ID:"fixture"});
  const headers={origin,host:"halo.test","x-halo-github":"1"};
  const calls=[];
  t.mock.method(global,"fetch",async(url,options)=>{
    calls.push([url,options]);
    if (url.endsWith("/device/code")) return Response.json({device_code:"hidden1",user_code:"ABCD"});
    if (url.endsWith("/access_token")) return Response.json({access_token:"hidden2"});
    assert.equal(options.headers.Authorization,"Bearer hidden2");
    return Response.json([{full_name:"a/b",private:true}]);
  });
  async function request(body) {
    let code=200;
    return handler({method:"POST",headers,body},{
      setHeader(k,v) {
        if(k==="Set-Cookie"){
          assert.match(v,/HttpOnly; Secure; SameSite=Strict/);
          assert.doesNotMatch(v,/hidden/);
          headers.cookie=v.split(";")[0];
        }
      },
      status(n){code=n;return this;},
      json(data){assert.doesNotMatch(JSON.stringify(data),/hidden/);return {code,data};}
    });
  }
  assert.equal((await request({action:"start"})).data.code,"ABCD");
  assert.equal(JSON.parse(calls[0][1].body).scope,"public_repo");
  assert.equal((await request({action:"poll"})).data.signedIn,true);
  assert.deepEqual((await request({page:1})).data.repos,[{name:"a/b",private:true}]);
  for(const path of ["/hooks","/compare/main...other","/commits/..","/git/refs","/pulls","/../../user","https://example.com"])
    assert.equal((await request({repo:"a/b",path})).code,400);
  assert.equal(calls.length,3);
  const compare="/compare/"+"a".repeat(40)+"..."+"b".repeat(40);
  await request({repo:"a/b",path:compare});
  assert.ok(calls.at(-1)[0].endsWith(compare));
  await request({repo:"a/b",path:"/pulls",body:{base:"main",head:"topic/new",title:"Test",draft:false}});
  assert.equal(JSON.parse(calls.at(-1)[1].body).draft,true);
  headers.origin="https://other.test";
  assert.equal((await request({page:1})).code,403);
  headers.origin=origin;
  headers.cookie+="bad";
  assert.equal((await request({page:1})).code,401);
});
