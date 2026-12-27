const { fitModels } = require("../web/local-fit.js");
const { test } = require("node:test");
const assert = require("node:assert/strict");

test("unknown and below-estimate memory do not produce a recommendation", () => {
  const report = fitModels({});
  assert.equal(report.recommended, null);
  assert.ok(report.options.every(row => row.fit === "unknown"));
  assert.equal(fitModels({ ramGiB: "2" }).recommended, null);
});

test("shared graphics memory is not counted separately", () => {
  const shared = fitModels({ ramGiB: 4, vramGiB: 16, gpuType: "shared" });
  assert.equal(shared.recommended, null);
  assert.ok(shared.options.every(row => row.path !== "gpu"));
  assert.match(shared.note, /not counted/i);
});

test("longer context increases estimates and prefers a smaller model", () => {
  const short = fitModels({ vramGiB: 4, gpuType: "dedicated", context: 2048 });
  const long = fitModels({ vramGiB: 4, gpuType: "dedicated", context: 16384 });
  assert.equal(short.recommended, "qwen2.5:3b");
  assert.equal(long.recommended, "qwen2.5:1.5b");
  assert.ok(short.options[0].gpuGiB < long.options[0].gpuGiB);
});

test("manual inputs are bounded and blank inputs remain unknown", () => {
  for (const value of [-1, "NaN", "Infinity", 4097, true]) {
    assert.throws(() => fitModels({ ramGiB: value }), RangeError);
  }
  assert.equal(fitModels({ ramGiB: "" }).recommended, null);
  assert.throws(() => fitModels({ context: "4096.8" }), RangeError);
  assert.throws(() => fitModels({ context: 32768 }), RangeError);
});

test("startup suggestions require headroom, reuse suitable installs and respect smaller limits",()=>{
  const {startingModel} = require("../web/local-fit.js");
  const report=fitModels({ramGiB:16,vramGiB:12,gpuType:"dedicated"});
  const disk=free_bytes=>({free_bytes});
  assert.equal(startingModel(report,{}),null);
  assert.equal(startingModel(report,disk(1.98e9)),null);
  assert.equal(startingModel(report,disk(1.99e9)).model,"qwen2.5:1.5b");
  assert.equal(startingModel(report,disk(2.9e9)).model,"qwen2.5:3b");
  assert.equal(startingModel(report,disk(20e9),4.7).model,"qwen2.5:3b");
  assert.equal(startingModel(report,{free_bytes:20e9,models:["qwen2.5:1.5b"]}).model,"qwen2.5:1.5b");
  assert.equal(startingModel(fitModels({}),disk(20e9)),null);
});
