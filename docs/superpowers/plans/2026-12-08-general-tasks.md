# General tasks implementation plan

Spec: ../specs/2026-12-08-adaptive-general-tasks-design.md (approved in chat).

1. Implement a shared, dependency-injected JavaScript task engine: eligible model pool, cost ordering, bounded planning, dependency handoffs, schema checks, model assessment, selective retries, complete usage accounting, and simulation clearly distinct from live results.
2. Integrate the general task router into the existing desktop/web form. Add editable routing pool settings, local discovery and custom API models, progress and step metrics. Keep the Workbench as a single task-routing flow.
3. Retire the legacy Python direct endpoints; local desktop and hosted general tasks use the same JavaScript engine and provider bridge. Add all installed Ollama models to discovery and serve the new assets.
4. Run targeted engine and server regression checks, review the complete patch independently, fix material findings, and copy only this task's files back to the original checkout after checking for concurrent edits.

No deployment, rebuild of the executable, or credentialed inference is implied. Provider prices and account free tiers are operator settings rather than assumed facts.
