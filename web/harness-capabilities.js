/* Evidence for one structured-response contract, not tool execution or model ranking. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("./general-workflow.js"), require("./model-catalogue.js"));
  } else {
    root.HaloHarness = factory(root.HaloTasks, HaloCatalogue);
  }
})(globalThis, (tasks, catalogueApi) => {
  "use strict";

  const providers = new Set(["ollama", "anthropic", "openai", "gemini", "groq", "openrouter"]);
  const maxResponseBytes = 64_000;
  const fixtures = Object.freeze({
    valid: '{"answer":"The sample is blue.","handoff":"Sample color: blue."}',
    "missing-handoff": '{"answer":"The sample is blue."}',
    "not-json": "The sample is blue.",
  });

  function checkStructuredAnswer(response) {
    if (typeof response !== "string" || response.length > maxResponseBytes ||
        new TextEncoder().encode(response).byteLength > maxResponseBytes) {
      return { state: "failed", issue: "response-size" };
    }
    let parsed;
    try { parsed = JSON.parse(response); }
    catch { return { state: "failed", issue: "json" }; }
    try { tasks.checkAnswer(parsed); }
    catch { return { state: "failed", issue: "answer-or-handoff" }; }
    return { state: "passed", issue: null };
  }

  function checkManualTrial(response) {
    const result = checkStructuredAnswer(response);
    // The validator already bounded and parsed this string. Never return its contents.
    const answer = result.state === "passed"
      ? (JSON.parse(response).answer.trim().toLowerCase() === "blue" ? "match" : "mismatch")
      : "not-checked";
    return { ...result, answer };
  }

  function isIdentified(selection) {
    return Boolean(selection && providers.has(selection.provider) &&
      catalogueApi.validModelId(selection.provider, selection.model));
  }

  function isRoutingAlias(selection) {
    return selection.model === "auto" ||
      (selection.provider === "openrouter" &&
        (selection.model.startsWith("~") || selection.model.startsWith("openrouter/")));
  }

  function assessCompatibility({ selection, catalogue, observation } = {}) {
    if (!isIdentified(selection)) {
      return { connection: "no-selection", declaration: "unknown", contract: "not-tested" };
    }
    const connection = selection.configured === true ? "configured" :
      selection.configured === false ? "not-configured" : "unknown";
    let declaration = "unknown";
    const record = catalogue?.record;
    const declared = selection.provider === "openrouter" && !isRoutingAlias(selection) &&
      catalogue?.status === "fresh" && record?.model === selection.model &&
      Array.isArray(record.input) && record.input.includes("text") &&
      Array.isArray(record.output) && record.output.includes("text") && Array.isArray(record.parameters);
    if (declared && record.parameters.includes("structured_outputs")) declaration = "provider-declared";
    else if (declared && record.parameters.includes("response_format")) declaration = "format-only";

    // Only a trusted caller may supply an actual provider observation. The
    // selected/returned IDs and any reviewed artifact version must match.
    const sameObservedRoute = connection === "configured" && !isRoutingAlias(selection) &&
      observation?.kind === "provider-response" && observation.provider === selection.provider &&
      observation.model === selection.model && (!selection.version || observation.version === selection.version);
    return { connection, declaration,
      contract: sameObservedRoute ? checkStructuredAnswer(observation.response).state : "not-tested" };
  }

  function recordWorkbenchAnswer({ selection, returnedModel, stage, response, at } = {}) {
    if (!isIdentified(selection) || isRoutingAlias(selection) || selection.configured !== true ||
        returnedModel !== selection.model || !["solve", "synthesize"].includes(stage) ||
        typeof response !== "string" || !Number.isFinite(at)) return null;
    return { kind: "workbench-contract", provider: selection.provider, model: selection.model,
      state: checkStructuredAnswer(response).state, at };
  }

  function recentWorkbenchContract(selection, observation, now = Date.now()) {
    if (!isIdentified(selection) || isRoutingAlias(selection) || selection.configured !== true ||
        observation?.kind !== "workbench-contract" || observation.provider !== selection.provider ||
        observation.model !== selection.model || !["passed", "failed"].includes(observation.state) ||
        !Number.isFinite(observation.at) || !Number.isFinite(now) ||
        now < observation.at || now - observation.at > 15 * 60 * 1000) return "not-tested";
    return observation.state;
  }

  function runFixture(id) {
    return Object.hasOwn(fixtures, id) ? checkStructuredAnswer(fixtures[id]) : null;
  }

  return Object.freeze({ assessCompatibility, checkStructuredAnswer, recordWorkbenchAnswer, recentWorkbenchContract, runFixture, checkManualTrial });
});
