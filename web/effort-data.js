(function (root) {
  "use strict";
  const levels = ["none", "minimal", "low", "medium", "high", "xhigh", "max"];
  const missing = "Not available per setting";
  const models = [
    {
      id: "gpt-5.4", label: "OpenAI GPT‑5.4", endpoint: "OpenAI Responses API · reasoning.effort",
      modes: ["none", "low", "medium", "high", "xhigh"], defaultMode: "none",
      source: "https://developers.openai.com/api/docs/models/gpt-5.4",
      note: "The two published quality results below come from different workloads and do not isolate the effect of effort.",
    },
    {
      id: "gpt-6.2-astra", label: "OpenAI GPT‑6.2 Astra", endpoint: "OpenAI Responses API · reasoning.effort",
      modes: ["low", "medium", "high", "xhigh", "max"],
      source: "https://developers.openai.com/api/docs/guides/deployment-checklist",
      note: "The Responses API rejects none. This snapshot includes no comparable per-setting measurements.",
    },
    {
      id: "claude-opus-4-6", label: "Claude Opus 4.6", endpoint: "Anthropic Messages API · output_config.effort",
      modes: ["low", "medium", "high", "max"], defaultMode: "high",
      source: "https://platform.claude.com/docs/en/build-with-claude/effort",
      note: "Anthropic documents this control for the Claude API. Partner API support may differ.",
    },
    ...["20b", "120b"].map(size => ({
      id: `groq:openai/gpt-oss-${size}`, label: `Groq GPT‑OSS ${size.toUpperCase()}`,
      endpoint: "Groq Chat Completions API · reasoning_effort",
      modes: ["low", "medium", "high"], defaultMode: "medium",
      source: "https://console.groq.com/docs/api-reference",
      note: `HALO can send this setting to Groq’s openai/gpt-oss-${size} endpoint when that exact model is selected. This does not apply to the OpenRouter or local versions. No comparable per-setting measurements are included.`,
    })),
  ];
  const gpt54Evidence = {
    none: { quality: "OmniDocBench: 0.109 normalized edit distance (lower is better)", scope: "Document parsing; not comparable to MMMU-Pro." },
    xhigh: { quality: "MMMU-Pro: 81.2% success", scope: "Visual reasoning without tools; not comparable to OmniDocBench." },
  };
  function rowsFor(modelId) {
    const model = models.find(item => item.id === modelId);
    if (!model) return [];
    return levels.map(level => {
      const supported = model.modes.includes(level);
      const evidence = model.id === "gpt-5.4" ? gpt54Evidence[level] : null;
      return {
        level,
        support: supported ? (level === model.defaultMode ? "Supported (default)" : "Supported") : "Unsupported",
        quality: evidence?.quality ?? (supported ? missing : "Not applicable"),
        latency: supported ? missing : "Not applicable",
        usage: supported ? missing : "Not applicable",
        scope: evidence?.scope ?? "",
      };
    });
  }
  const exported = {
    models, rowsFor, checkedOn: "2026-12-09", snapshot: "v2",
    benchmarks: "https://openai.com/index/introducing-gpt-5-4/",
  };
  if (typeof module === "object" && module.exports) module.exports = exported;
  else root.HaloEffortData = exported;
})(globalThis);
