import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { createAssistantMessageEventStream } from "@earendil-works/pi-ai";
import { runPiPreview } from "./preview.mjs";

const cost = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 };
const model = { id: "fixture", name: "Fixture", api: "openai-completions", provider: "fixture",
  baseUrl: "http://127.0.0.1:1", input: ["text"], reasoning: false, cost, contextWindow: 4096, maxTokens: 512 };
const usage = { ...cost, totalTokens: 0, cost: { ...cost, total: 0 } };
const patch = "diff --git a/src/app.js b/src/app.js\n--- a/src/app.js\n+++ b/src/app.js\n@@ -1 +1 @@\n-old\n+new\n";
const call = (id, name, args) => ({ type: "toolCall", id, name, arguments: args });
function stream(content) {
  const stopReason = content.some(block => block.type === "toolCall") ? "toolUse" : "stop";
  const message = { role: "assistant", content, api: model.api, provider: model.provider,
    model: model.id, usage, stopReason, timestamp: Date.now() };
  const s = createAssistantMessageEventStream();
  s.push({ type: "start", partial: message });
  s.push({ type: "done", reason: stopReason, message });
  return s;
}
test("Pi pairs approved evidence and returns a reviewable, unapplied patch", async () => {
  let calls = 0;
  const result = await runPiPreview({
    task: "Change the title", model, sources: [{ id: "app-1", text: "old" }],
    streamFn: (_, context) => {
      calls++;
      if (calls === 1) return stream([call("read", "read_approved_excerpt", { id: "app-1" })]);
      const result = context.messages.find(x => x.role === "toolResult");
      assert.equal(result.toolCallId, "read");
      assert.equal(result.content[0].text, "old");
      return stream([call("proposal", "propose_patch", { diff: patch })]);
    },
  });
  assert.equal(calls, 2);
  assert.equal(result.status, "proposal-ready");
  assert.equal(result.proposal.sha256, createHash("sha256").update(patch).digest("hex"));
  assert.equal(result.proposal.diff, patch);
  assert.equal(result.proposal.applied, false);
});
test("unapproved text, shell, and tool-driven approval are unavailable", async () => {
  let calls = 0;
  const result = await runPiPreview({
    task: "Look up a source", model, sources: [{ id: "allowed", text: "fixture" }],
    streamFn: (_, context) => {
      calls++;
      if (calls === 1) return stream([call("fake", "read_approved_excerpt", { id: "unapproved" }),
        call("shell", "bash", { command: "ignored" })]);
      const results = context.messages.filter(x => x.role === "toolResult");
      assert.equal(results.length, 2);
      assert.ok(results.every(x => x.isError));
      return stream([{ type: "text", text: "No authorized evidence." }]);
    },
  });
  assert.equal(result.proposal, null);
});
test("repeat tool requests cannot exceed the model-turn budget", async () => {
  let calls = 0;
  const result = await runPiPreview({
    task: "Find a title", model, sources: [{ id: "allowed", text: "fixture" }],
    maxModelCalls: 2,
    streamFn: () => stream([call("read-" + ++calls, "read_approved_excerpt", { id: "allowed" })]),
  });
  assert.equal(calls, 2);
  assert.equal(result.status, "budget-exhausted");
});

test("the operator can review Pi's exact diff then stage it only in a scratch tree",
  { skip: process.platform === "win32" }, async t => {
    const fixture = mkdtempSync(join(tmpdir(), "halo-pi-fixture-"));
    t.after(() => rmSync(fixture, { recursive: true, force: true }));
    const project = join(fixture, "project");
    mkdirSync(join(project, "src"), { recursive: true });
    const source = join(project, "src", "app.js");
    writeFileSync(source, "old\n");
    const git = (...args) => execFileSync("git", ["-c", "core.hooksPath=/dev/null", ...args],
      { cwd: project, stdio: "pipe" });
    git("init", "--quiet", "--template=");
    git("add", "--", "src/app.js");
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@localhost", "commit", "-qm", "Fixture");
    let calls = 0;
    const proposed = await runPiPreview({ task: "Change the title", model,
      sources: [{ id: "app-1", text: "old" }],
      streamFn: () => stream([++calls === 1
        ? call("read", "read_approved_excerpt", { id: "app-1" })
        : call("proposal", "propose_patch", { diff: patch })]),
    });
    assert.equal(proposed.status, "proposal-ready");
    const patchFile = join(fixture, "proposal.diff");
    writeFileSync(patchFile, proposed.proposal.diff);
    const replay = (...args) => execFileSync("python3",
      ["-m", "halo_replay", "--project-root", project, "--patch", patchFile, ...args],
      { cwd: fileURLToPath(new URL("../../", import.meta.url)), encoding: "utf8",
        env: { ...process.env, TMPDIR: fixture, PYTHONDONTWRITEBYTECODE: "1" } });
    const preview = replay("preview");
    assert.ok(preview.includes(proposed.proposal.sha256));
    assert.equal(readFileSync(source, "utf8"), "old\n");
    const approval = /^Approval SHA-256: ([0-9a-f]{64})$/m.exec(preview)[1];
    const applied = replay("apply", "--approve", approval);
    const destination = /^Worktree: (.+)$/m.exec(applied)[1];
    assert.equal(readFileSync(join(destination, "src", "app.js"), "utf8"), "new\n");
    assert.equal(readFileSync(source, "utf8"), "old\n");
  });
