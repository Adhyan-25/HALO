# What Workbench Estimate uses

In **Workbench**, enter a task and open **Tools → Check cost and context**. HALO estimates the first model call without sending your prompt. Later steps, repairs and fallbacks can add usage; the estimate is not a quote or a provider-enforced billing cap.

| Route | When HALO has a first-call API cost estimate |
| --- | --- |
| Installed Ollama | $0 in provider API charges. The check does not estimate machine resources or the model's usable context. |
| Built-in OpenAI GPT-4o and GPT-4o mini, Anthropic Claude 4.x, and Gemini 2.5 | HALO ships model-specific input and output rates. These are bundled estimates, not a live tariff or an entitlement to free usage. Check the [OpenAI](https://developers.openai.com/api/docs/pricing), [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing), or [Gemini](https://ai.google.dev/gemini-api/docs/pricing) API price for your account. |
| Groq GPT-OSS 20B/120B | Unknown by default. Groq publishes [model prices](https://console.groq.com/docs/models) and [account rate limits](https://console.groq.com/docs/rate-limits), but HALO does not import them into the estimate. A free-tier label isn't evidence that your request is free or that quota is available. |
| OpenRouter, including Auto Free | Unknown by default in Estimate. Add models may display [published catalogue metadata](https://openrouter.ai/docs/api/api-reference/models/get-models), but Estimate does not read those prices or context values. Auto Free also doesn't identify a single fixed underlying model in advance. |
| Custom cloud identifiers | Unknown until you configure both token rates for that exact provider and model. Rates for one provider or endpoint shouldn't be reused for a different one. |

## If the estimate says “unknown”

- In **Settings → Routing pool**, enter the provider's input and output prices per million tokens and the context limit for that exact cloud model. Use a conservative context allowance for the exact model; HALO compares estimated input plus reserved output, not the provider’s separate input and output ceilings. Cloud context stays unknown until configured; “unknown” doesn't mean unlimited or incompatible.
- A run with a dollar allowance won't start on a route whose cost is unknown. Without a dollar allowance, an unknown price can still be eligible under your other settings. Keep the allowance if unestimated spend is unacceptable.
- **My account provides this model free** is your confirmation. It makes this estimate $0; it doesn't validate billing or refresh quotas. It also doesn't make a model eligible for **Strict Zero Cost** on its own.
- Estimates do not confirm that a key works or that enough quota remains. Provider account data, invoices, and actual usage are separate.

Fixture tests cover configured rates and context, unknown metadata and price-based admission. The Windows package has been built; the Estimate interaction on physical Windows/WebView2 is still unverified.
