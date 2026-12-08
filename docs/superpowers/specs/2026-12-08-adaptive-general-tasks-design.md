# HALO intelligent model routing

## Product direction

HALO is a cost-aware intelligent model router. It brings local and connected cloud models into one workbench, plans complex tasks into smaller steps, and allocates each step to an eligible model based on configured price, limits, and observed outcomes. It can assess results, retry, escalate, compare routes, and show usage through one task input.

## User flow

- The user enters one task in the Workbench.
- Settings control the enabled model pool, provider connections, routing policy, task breakdown, token allowance, and optional estimated spend limit.
- Adaptive routing begins with the lowest estimated-cost eligible model, subject to model limits and prior outcomes. A step can retry or escalate when its assessment reports unresolved issues.
- The trace explains the model choice, prompt, usage, assessment, retries, and handoffs. Users can compare adaptive, selected-model-only, and fallback-model-only policies.

## Architecture

Use the existing shared browser task engine for hosted and desktop Workbench behavior. Keep local discovery in the Python service and use the existing relay for user-connected providers. No paid LLM, GPU, or hosted weights are required for routing decisions. Model inference uses only a user's connected provider or local model. HALO is a router and has no built-in inference simulator.

## Guardrails

- Model-planning effort is an estimate, not measured compute.
- Model self-assessment is labeled as an assessment; it is not a factuality guarantee.
- Token and price admission use the available metadata and may differ from provider billing.
- Never silently make a billable generation call to inspect or validate a model connection.
- Do not send requests to disabled models or imply a response exists when no connected model is available.
