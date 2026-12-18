import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import test from "node:test";

const model = n => `fixture:${n}`;
const digest = "sha256:" + "a".repeat(64);
const candidates = n => Array.from({ length:n }, (_,i) => ({modelId:model(i), expectedDigest:digest}));

// Exercise the same one-shot stdin protocol as the desktop host. No daemon,
// downloads or inference: the child may call only the two discovery endpoints.
function scan(candidates, {vision=false, scenario="", blockSdk=false}={}) {
  const preload = `
    import assert from "node:assert/strict";
    import { registerHooks } from "node:module";
    const catalog = ${JSON.stringify(candidates)};
    const scenario = ${JSON.stringify(scenario)};
    const stats = {tags:0, shows:0, inflight:0, peak:0};
    if (${blockSdk}) registerHooks({resolve(specifier,context,next) {
      if (specifier.startsWith("@earendil-works/")) throw Error("Pi SDK loaded by metadata-only scan");
      return next(specifier,context);
    }});
    globalThis.fetch = async (url, options) => {
      assert.equal(options.redirect,"error");
      assert.ok(options.signal);
      if (url === "http://127.0.0.1:11434/api/tags") {
        stats.tags++;
        if (scenario === "offline") throw Error("fixture offline");
        const rows = catalog.map(c => ({name:c.modelId, size:5, digest:"a".repeat(64)}));
        if (scenario === "invalid") {
          rows[1].remote_host = "fixture";
          rows[2].digest = "b".repeat(64);
          rows.push({...rows[3]});
        }
        return Response.json({models:rows});
      }
      assert.equal(url, "http://127.0.0.1:11434/api/show");
      const {model} = JSON.parse(options.body);
      stats.shows++;
      stats.peak = Math.max(stats.peak, ++stats.inflight);
      await new Promise(resolve => setImmediate(resolve));
      stats.inflight--;
      const caps = scenario === "invalid" && model === "fixture:4" ? ["tools"] : ["vision","tools"];
      if (scenario === "invalid" && model === "fixture:5") return new Response(null,{status:503});
      return Response.json({model_info:{}, capabilities:caps});
    };
    process.on("exit",() => console.error(JSON.stringify(stats)));
  `;
  const proc = spawnSync(process.execPath, ["--import","data:text/javascript,"+encodeURIComponent(preload),
    fileURLToPath(new URL("./run-agent.mjs", import.meta.url))],
    {input:JSON.stringify({candidates,vision}),encoding:"utf8",timeout:20000});
  assert.equal(proc.error, undefined);
  assert.equal(proc.status, 0, proc.stderr);
  return {eligible:JSON.parse(proc.stdout).eligible, stats:JSON.parse(proc.stderr.trim().split("\n").at(-1))};
}

test("one local inventory read per picker scan, with bounded metadata concurrency and stable order", () => {
  const rows = candidates(12);
  const {eligible,stats} = scan(rows);
  assert.deepEqual(eligible,rows.map(row=>row.modelId));
  assert.equal(stats.tags,1);
  assert.equal(stats.shows,12);
  assert.equal(stats.peak,4);
});

test("picker skips unverified models and partial failures, and loads no Pi runtime", () => {
  const {eligible,stats} = scan(candidates(7),{vision:true,scenario:"invalid",blockSdk:true});
  assert.deepEqual(eligible,[model(0),model(6)]);
  assert.equal(stats.tags,1);
  assert.equal(stats.shows,4);
});

test("empty or offline model discovery returns no candidates", () => {
  assert.deepEqual(scan([],{blockSdk:true}),{eligible:[],stats:{tags:0,shows:0,inflight:0,peak:0}});
  const {eligible,stats} = scan(candidates(4),{blockSdk:true,scenario:"offline"});
  assert.deepEqual(eligible,[]);
  assert.equal(stats.tags,1);
  assert.equal(stats.shows,0);
});
