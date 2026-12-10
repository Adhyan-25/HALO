const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const test = require("node:test");
const assert = require("node:assert/strict");

const cases = [
  ["dolphin-phi:2.7b-v2.6","c5761fc772409945787240af89a5cce01dd39dc52f1b7b80d080a1163e8dbe10",
    "aa1ef4a59a831c9b224ffc7d2312a3b3abb18d8f54ac095178e342522e3a6b7b","Dolphin Phi"],
  ["huihui_ai/qwen3-abliterated:1.7b-v2","6bd3771e56ee9b63548fed8e19b7a763fdcffaeae3fac9c219531b1382f5afaa",
    "c64712d59dbcb93f0028ab52f89db62b420e5b80fb17dfe3ee31cc7bcf3c301b","Huihui Qwen3"],
];

test("Desktop labels only exact installed reviewed manifests; refresh and hosted stay honest", () => {
  const source = fs.readFileSync(path.resolve(__dirname,"../web/task-routing-ui.js"),"utf8");
  const from = source.indexOf("const reviewedCommunityModels =");
  const to = source.indexOf("async function refreshInstalledTaskModels",from);
  const desktop = {runtime:"local",desktop:true,local_model_versions:{}};
  const context = {MODELS:[],runtimeInfo:desktop};
  const install = vm.runInNewContext(source.slice(from,to)+"\ninstallLocalTaskModels;",context);
  for (const [tag, release, observed, friendly] of cases) {
    const alias = tag.split(":")[0]+":latest";
    const stale = "f".repeat(64);
    desktop.local_model_versions = {[tag]:"sha256:"+release,[alias]:"sha256:"+release};
    install([tag,alias]);
    assert.match(context.MODELS[0].label,new RegExp(friendly,"i"));
    assert.equal(context.MODELS[0].model,tag);
    assert.equal(context.MODELS[1].label,alias);
    desktop.local_model_versions[tag] = "sha256:"+observed;
    install([tag]);
    assert.match(context.MODELS[0].label,new RegExp(friendly,"i"));
    assert.match(context.MODELS[0].sub,/local rebuild/i);
    for (const digest of [undefined,"sha256:"+stale,release.slice(0,12)]) {
      desktop.local_model_versions[tag] = digest;
      install([tag]);
      assert.equal(context.MODELS[0].label,tag);
    }
    desktop.desktop = false;
    desktop.local_model_versions[tag] = "sha256:"+release;
    install([tag]);
    assert.equal(context.MODELS[0].label,tag);
    desktop.desktop = true;
    install([]);
    assert.equal(context.MODELS.length,0);
  }
});
