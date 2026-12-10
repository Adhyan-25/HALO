# Community local-model onboarding (roadmap #12)

**Desktop inventory implemented; downloads, execution and routing changes remain deferred.** Open HALO Desktop → Settings → Community models on desktop → Load inventory. It reads a bounded Ollama tag list over loopback only. Nothing loads until you choose it. The inventory does not change existing Workbench eligibility and is not a curated catalogue or recommendation.

To record an uncensored label, review the publisher's model card yourself and use **Record publisher label** on the exact installed tag. HALO stores the label, HTTPS model-card URL and optional license name in local desktop browser storage. It never fetches the URL, verifies that claim, or infers anything from the model name. Labels are tied to the observed full digest; a changed or missing digest never inherits the label. The inventory does not accept labels for reported cloud-backed entries. Absence of a cloud hint does not verify local execution.

The inventory presents unknown RAM/VRAM requirements explicitly. **Model size** is not a memory estimate. For this inventory, license/source come from operator-entered review notes; the inventory does not call Ollama model details or expose arbitrary provider metadata. Remove a label in the inventory; local storage keeps at most 32 labels.

The standard Desktop model picker uses friendly publisher labels for two reviewed, exact tag and full manifest matches: [Dolphin Phi 2.6](https://ollama.com/library/dolphin-phi:2.7b-v2.6) and [Huihui Qwen3 1.7B v2](https://ollama.com/huihui_ai/qwen3-abliterated:1.7b-v2). It distinguishes an identified publisher release from a reviewed local rebuild. Unrecognized versions and aliases keep their ordinary tag names. These labels are display-only: they do not install models, change routing, certify safety or prove offline execution. Incognito behavior is unchanged.

## Proposed requirements for future execution approval

| Field | Evidence and display rule |
| --- | --- |
| Model and version | Exact installed name/tag and manifest digest from [Ollama List models](https://docs.ollama.com/api/tags). Show a short digest with the full value available. A matching digest identifies the observed artifact; it is not proof of publisher identity or safety. |
| Source | Publisher and model-card URL supplied and reviewed by the operator, including base and derivative models where applicable. Do not infer ownership from the tag or automatically fetch a user-entered URL. Show **Unverified** if missing. |
| License | For a name already returned by discovery, [Ollama Show model details](https://docs.ollama.com/api-reference/show-model-details) can report license layers, or combined license text on older versions. Compare against the publisher's terms before recording a review; do not infer permissions from a missing field. Keep only reviewed metadata, not response dumps, prompts, templates, or local paths. |
| Size and memory | Show positive reported bytes as **Model size**, not RAM or VRAM. Display configured context and separate RAM/VRAM estimates only where the existing #07 estimator assumptions apply; otherwise show **Unknown**. An estimate is not a speed or fit guarantee. [Ollama context guidance](https://docs.ollama.com/context-length) explains that longer context uses more memory. |
| Execution location | Treat ambiguous or cloud-backed entries as **Not confirmed local**. Ollama cloud models can be reached using its local API, so loopback alone or a name heuristic is not proof. Evaluate the deployment's local-only configuration separately before any future execution approval. [Cloud models](https://docs.ollama.com/cloud/models), [Local FAQ](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features). |
| Explicit enablement | Default **Not enabled for routing**. This is a disabled state indicator, not a toggle in this first phase. Any subsequent opt-in must be separate from installation and tied to the reviewed local runtime, exact name and digest. A missing or changed digest, uncertain provenance/license/locality, or unknown or insufficient fit leaves onboarding pending. |

## Maintainer acceptance checklist

- With Ollama unavailable or metadata missing/invalid, render empty or unknown states without failing the workbench. Do not guess licenses, locality or hardware fit.
- An installed model does not gain eligibility just by appearing. A reused tag with a new digest does not inherit a prior review or any future opt-in. Evaluate routing changes separately from this inventory.
- No pulls, inference, external catalogue scraping, telemetry, prompt upload, or cloud fallback triggered from the inventory. Preserve HALO's local-only and fallback settings and keep discovery metadata on the desktop. Do not expose the model inventory through the hosted workbench.
- Treat model names, source metadata and embedded license text as untrusted data, never as instructions. Use synthetic fixtures covering unknown source/license, a changed digest, cloud-backed or ambiguous entries, and unknown memory. No paid providers or real model calls are needed to test the mock.
