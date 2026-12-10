const test = require("node:test");
const assert = require("node:assert/strict");
const png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aUloAAAAASUVORK5CYII=";
const origin = "https://halo.example";
const image = {mime_type: "image/png", data: png};
const body = {provider:"gemini",model:"gemini-2.5-flash",prompt:"What is visible in this fixture?",stage:"solve",
  max_output_tokens:80, api_key:"fixture-key",image,image_cloud_consent:true,strict_zero_cost:false};

async function post(input, {marker = true, suppliedOrigin = origin, raw} = {}) {
  const {POST} = await import("../api/relay.mjs");
  return POST(new Request(origin + "/api/relay", {method:"POST", headers: {
    "Content-Type":"application/json", Origin:suppliedOrigin, ...(marker && {"X-HALO-Image":"1"}),
  }, body:raw ?? JSON.stringify(input)}));
}

test("Gemini text and image go together in exactly one call with no redirects", async t => {
  const mock = t.mock.method(global, "fetch", async (url, options) => {
    assert.equal(url, "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent");
    assert.equal(options.redirect, "error");
    assert.deepEqual(JSON.parse(options.body).contents, [{role:"user",parts:[
      {text:body.prompt}, {inlineData:{mimeType:"image/png",data:png}},
    ]}]);
    return Response.json({candidates:[{content:{parts:[{text:'{"answer":"A fixture pixel."}'}]}}]});
  });
  const response = await post(body);
  assert.equal(response.status, 200);
  const json = await response.json();
  assert.equal(json.text, '{"answer":"A fixture pixel."}');
  assert(!JSON.stringify(json).includes(png));
  assert.equal(mock.mock.callCount(),1);
});

test("wrong route, policy, consent, shape or bytes never call a model or fall back to text", async t => {
  const mock = t.mock.method(global, "fetch", () => { throw new Error("unexpected fetch"); });
  for (const invalid of [
    {model:"gemini-2.5-pro"},{model:"models/gemini-2.5-flash"},{provider:"openrouter"},
    {provider:"ollama"},{strict_zero_cost:true},{image_cloud_consent:false},{stage:"plan"},
    {prior_turns:[{}]}, {image:null},{image:[image]},{image:{...image,mime_type:"image/jpeg"}},
    {image:{...image,data:"https://example.invalid/image.png"}},{image:{...image,data:png + "A"}},
    {image:{...image,data:"A".repeat(2_796_208)}},
  ]) assert.equal((await post({...body,...invalid})).status,400,JSON.stringify(Object.keys(invalid)));
  assert.equal((await post(body,{marker:false})).status,400);
  assert.equal((await post(body,{suppliedOrigin:"https://other.invalid"})).status,403);
  assert.equal((await post(body,{raw:" ".repeat(3_050_001)})).status,413);
  assert.equal((await post(body,{marker:false,raw:" ".repeat(210_001)})).status,413);
  assert.equal(mock.mock.callCount(),0);
});
