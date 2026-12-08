# HALO adaptive general tasks

## User intent

HALO brings locally installed models and connected free or paid API models into one application. A user submits a task without needing source notes. HALO uses the cheapest eligible model first, divides complex work into steps, passes focused context between steps, and uses stronger models only where justified. Users can compare results and resource use.

## Current gap

The browser form and Python input validation require notes. The browser and Python workflows support only evidence extraction and quotation composition. Their validators require exact source quotations, so making the field optional would not implement general task execution. The current picker has two routing slots rather than an eligible model pool.

## Proposed behavior

- General task is the default workflow. Source notes are optional context. Cited brief remains an explicit workflow with source requirements and citation checks.
- The model catalog shows discovered local models and configured API models. Users choose which models automatic routing may use and can pin a model for manual runs. Account access and quotas determine actual availability.
- A simple request uses one answer stage; complex requests use a bounded plan of at most five sequential steps with explicit dependencies, expected deliverables, and check criteria. Planning, checks, retries, and final synthesis all count toward resource usage.
- Routing starts with the cheapest eligible connected model satisfying the stage requirements and context limit. Unknown price is shown explicitly and does not rank as free. Local inference carries latency and hardware costs even when it has no API bill. Paid escalation is allowed only within the configured allowance.
- Each stage receives the task, relevant optional context, and required predecessor outputs. Cap handoff size and output limits. Independent outputs are reused; a failed stage does not rerun successful predecessors.
- Check structured output and explicit task constraints deterministically where possible. General answer quality requires separate evaluation; model self-confidence alone cannot trigger a success claim. A model judge is labeled as a model assessment and its cost is counted. Citation fidelity applies only to supplied evidence.
- Retry a failed stage once with the failure reason, then escalate that stage to the next eligible model if budget permits. Do not substitute simulator output into real runs. Stop with partial results and an explanation when no eligible model remains, allowance is exhausted, or usage is unknown.
- Show the plan, model per step, routing reason, actual reported tokens, latency, estimated cost when priced, check method and result, retries, and the final answer. Estimated effort before execution is distinct from measured usage afterward. Exact FLOPs are not inferred from task wording or cloud token counts.
- Comparisons are explicit user actions because they run extra inference. Compare the same task and constraints, include completion and evaluation method, and show actual per-policy cost; projected savings are labeled estimates unless a baseline was actually run.

## Architecture

Use one shared browser workflow engine for hosted and desktop interfaces, extending the existing provider bridge for general JSON task responses. Keep cited-brief validation as its own workflow. Add an eligible model pool and bounded stage executor with common admission accounting. Align the Python direct workflow entry point or clearly expose its supported workflow so desktop and direct API requests cannot silently diverge.

## Approaches

1. Make notes optional in the existing brief workflow: small edit, but still cannot execute the intended tasks.
2. Add a bounded general-task engine with an eligible model pool: recommended; fits current providers and traces while supporting measurable routing and selective escalation.
3. Build an unrestricted autonomous tool agent immediately: substantially wider scope, permissions, and evaluation needs. The initial general-task engine generates answers and artifacts; it does not claim to execute arbitrary machine actions.

## Delivery sequence

1. General task engine with optional notes, single-answer and planned-step paths, shared budget accounting, and appropriate result labels.
2. Eligible model pool, local discovery, explicit price and capability metadata, selective retries, and escalation.
3. Per-step usage view and explicit baseline comparisons using the same evaluation criteria.

## Validation needed

Exercise a question without notes, simple versus complex routing, optional context, source-required brief, multi-step dependency reuse, budget exhaustion during planning and retries, unknown pricing and usage, unavailable providers, local model discovery, simulated/live separation, and identical behavior in hosted and desktop interfaces.

## Boundary

This design replaces the narrow assumption that every task is a cited brief. No general-task implementation is claimed by this document. Review is required before implementing this wider behavior change.
