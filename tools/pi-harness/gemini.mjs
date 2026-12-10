import { createAssistantMessageEventStream } from "@earendil-works/pi-ai";
import { stream } from "@earendil-works/pi-ai/api/google-generative-ai";

const baseUrl = "https://generativelanguage.googleapis.com/v1beta";
const selectedModel = "gemini-3.5-flash-lite";
const endpoint = new URL(`${baseUrl}/models/${selectedModel}:streamGenerateContent?alt=sse`).href;
const transientError = "The selected Gemini model request failed.";

// Construct for one preview, only after the operator approves the selected
// cloud model and the exact task/excerpts that may be sent. Never use env keys.
export function createGeminiPiTransport({ modelId, apiKey, cloudConsent, fetch: request = globalThis.fetch } = {}) {
  if (cloudConsent !== true) throw new TypeError("Gemini requires explicit cloud consent for this preview.");
  if (modelId !== selectedModel) throw new TypeError("Select the supported Gemini Flash model.");
  if (typeof apiKey !== "string" || !apiKey.trim() || typeof request !== "function") {
    throw new TypeError("A Gemini credential and HTTP transport are required.");
  }
  const model = Object.freeze({ id: selectedModel, name: "Gemini 3.5 Flash-Lite", api: "google-generative-ai",
    provider: "google", baseUrl, input: Object.freeze(["text"]), reasoning: true,
    // No price estimate is surfaced or promised by this preview.
    cost: Object.freeze({ input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }),
    contextWindow: 1048576, maxTokens: 900 });
  return { model, streamFn(requested, context, { signal, maxTokens = 900 } = {}) {
    if (requested?.id !== model.id || requested.api !== model.api || requested.provider !== model.provider ||
        requested.baseUrl !== model.baseUrl) throw new TypeError("The selected Gemini model cannot be changed.");
    let sent = false;
    const provider = stream(model, context, { apiKey: apiKey.trim(), maxTokens: Math.min(maxTokens, 900),
      signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(45000)]) : AbortSignal.timeout(45000),
      maxRetries: 0, fetch: async (url, init) => {
        if (sent || new URL(url).href !== endpoint || init?.method !== "POST") throw new Error(transientError);
        sent = true;
        return request(url, { ...init, redirect: "error" });
      } });
    const safe = createAssistantMessageEventStream();
    (async () => {
      for await (const event of provider) {
        if (event.type === "error") {
          const { role, api, provider, model, usage, stopReason, timestamp } = event.error;
          safe.push({ type: "error", reason: event.reason,
            error: { role, api, provider, model, usage, stopReason, timestamp, content: [], errorMessage: transientError } });
        } else safe.push(event);
      }
      safe.end();
    })().catch(() => {
      safe.push({type:"error",reason:"error",error:{role:"assistant",api:model.api,
        provider:model.provider,model:model.id,stopReason:"error",content:[],timestamp:Date.now(),
        usage:{...model.cost,totalTokens:0,cost:{...model.cost,total:0}},errorMessage:transientError}});
      safe.end();
    });
    return safe;
  } };
}
