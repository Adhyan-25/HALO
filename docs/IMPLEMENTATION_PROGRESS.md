# HALO implementation progress

## Current handoff

### Shared Workbench skills

Import a Markdown skill under **+ → My skills**, review the instructions, save and enable it once per profile. Pinned models, Smart stages and comparisons use the same selection across provider and key changes. The composer shows active skills. Edits require fresh opt-in. Fillable templates retain the one-time draft flow. Incognito, files, tools and team runs exclude shared instructions.

Cost and context estimates include the selected instructions. The router measures each first-stage prompt once across models, keeps the original user goal and omits the injected field from saved prompts. Replies may still quote instructions. A local Windows test used a synthetic SKILL.md, Chrome, HALO’s loopback server and an installed Qwen 2.5 3B model. It returned the required heading in one call. Browser checks switched between simulated Ollama, OpenAI and Anthropic at 320 and 1440 pixels. Live cloud calls and billing were outside the test.

### Recover interrupted plain replies

Workbench keeps partial text from direct local or cloud replies after a length limit or interrupted stream. Continuation stays on the pinned route and requires a new click. No tool calls, Smart drafts or reviewer handoffs can resume this way. Browser fixtures cover Gemini, private Ollama, GGUF, changing routes, keyboard use, unsent drafts and unknown usage. No live provider calls.

### Keep GitHub drafts when the remote changes

Pull same-branch updates without discarding browser edits. Review conflicting versions together, merge manually or cancel. Reuse highlighted editor diffs before approval. Preserve Windows selections only for the same checkout, branch and tip. Browser fixtures cover moved heads, a deleted file, replacement links, keyboard cancellation and reviewed publication with a simulated remote. The editor suite uses disposable local files.

### Step 5. GitHub review and approval

Put repository, worktree, source and target, changes and recent checks together at approval. Validate both branch tips again before creating a draft. The real Git fixture covered separate approvals, unrelated files, branch changes, worktrees and cancellation. Web and native picker tests used simulated GitHub responses. No user repository was used for a test push.

### Step 4. Project review checkpoints

Save selected findings before the lead runs. Check the original folder and the observed files and listings with new Windows approval. Resume only a read-only plan. Covered stale and missing files, new folder tokens, denied reads, write rejection, and browser save and import using fixtures. Interrupted external commands still need manual inspection.

### Step 3. Smart quota handling and route review

Smart skips a model after an explicit quota failure within the current automatic run. Compare cloud attempts and time to first streamed text after revealing routes. Offline replay uses synthetic responses and pricing, with no live quality claim.

### Local model suggestions

Ollama setup combines estimated memory fit, installed models and free disk space with 1 GB headroom. It suggests a smaller download on a failed plain chat and never automatically pulls weights. Browser checks use synthetic hardware. Physical performance and peak memory across Windows machines remain unverified.

### First chat and pilot feedback

First drafts with a pinned model identify the destination. Model search includes familiar provider names and a clear action for empty results. Setup feedback is optional, previewable and local. The independent week-long pilot remains open.

### Home particle artwork

The home hero uses one particle canvas. Reduced motion and forced colors freeze the same artwork. Before the renderer is ready, the reserved space stays empty. No other ring appears during startup, scrolling or navigation. The browser and Windows icons and the social preview use stills from that renderer. The [roadmap](HALO_FEATURE_ROADMAP.md) now separates remaining work from shipped features.

### Windows feedback in Workbench

- HALO loads the existing Halodive 0.0.1 assembly and Windows input modules in-process. The optional composer tool handles local dictation. Ordinary desktop chat can request computer actions without using the menu. No second app, provider setup or API key copy.
- Exact supported launches and simple browser destinations skip model inference. Other computer requests use the normal Smart or pinned model path. HALO validates a complete plan before review, uses an expiring single-use ticket, and dispatches outside model retries. Unrelated answers and attached documents cannot start actions.
- Each ticket dispatches one action and returns a fresh target-window image, a change indicator and Windows OCR. The next action waits for a decision. A single refresh handles loading screens. Replacement plans require validation and review. Stop cancels the client request and prevents further input.
- The reviewed model stays pinned during feedback. Named cloud vision models can receive target-window JPEGs through HALO's existing OpenAI, Anthropic, Gemini, Groq and OpenRouter adapters after explicit screenshot review. Supported local Ollama models get images over loopback. Other models get OCR text. Feedback prompts and raw feedback replies are omitted from the run trace. Normal chat history can contain the final answer.
- Named source windows skip the initial model round trip. Unambiguous labelled numeric transfers can use Windows OCR. HALO verifies exact Notepad insertions against the same edit control and a changed capture. Ambiguous input falls back to the selected model. The workflow retains review of revised steps.
- In a two-window Windows fixture, the previous run took 42.78 seconds for three Qwen3-VL 2B calls. The revised numeric transfer took 1.54 seconds median over three runs with OCR and 15.76 seconds median over three different values with source OCR withheld, using one local vision call. Timings include the test driver, capture, input and verification. The fixture approves expected steps immediately. Cloud requests were tested with simulated endpoints, without measuring live network latency.
- Verified native typing, JPEG capture, changed pixels and OCR with synthetic speech and an offscreen Windows form. Local Ollama Qwen3-VL 2B read 42 from a generated Calculator fixture, proposed typing it into Notepad and recognized the simulated final window. Browser fixtures exercise model routing, cross-app changes and cancellation. Live cloud providers, real user documents and a physical headset were outside this check.
- To build locally, extract the pinned archive referenced by the Windows workflow into `build/halodive`, set `HALO_BUILD_HALODIVE=1`, run `python tools/build_desktop.py` and check `dist/HALO.exe --verify-halodive`. Use the same Windows Python environment for `python tests/windows_halodive.py`.

### Sidebar projects

- [x] Organize local chat IDs in named projects with collapse, pin, show more, move, new chat and removal. Link GitHub and multiple folder references. Project menus open files and create drafts through the editor. Browser folder handles last only until close. Windows path links require fresh selection after disconnect. See [sidebar projects](HALO_PROJECTS.md#sidebar-projects).
- [x] Exercise chat organization, browser save conflict detection and approved Windows file creation with isolated fixtures. Browser tests use a temporary browser filesystem and a simulated desktop picker.
- [x] [GitHub sync](HALO_PROJECTS.md#github-sync) adds approved Windows clone, clean fast-forward pull, reviewed text commits and single-commit push. Browser users can pull a default-branch tree and prepare text changes in memory before approving an atomic GitHub commit. Existing editor permissions remain separate.
- [x] Verified Windows Git operations with a disposable bare remote, including denial, stale edits, pre-staged work and upstream conflicts. Browser fixtures cover both UI flows, token clearing and cancellation. Read the public HALO repository through GitHub with the browser editor. Authenticated GitHub writes and physical Windows installation remain unverified.
- [x] GitHub sign-in and repository selection, branch switching and creation, isolated Windows worktrees and approved draft pull requests.


### Workbench performance and maintenance

- [x] Replace the 30-second reminder poll and 15-second dialog poll with one timer for the next deadline. No reminder timer runs in Incognito or without a future deadline. Refresh on focus, storage changes, local edits and mode changes. Cap long delays at the browser timer limit.
- [x] Share composer insertion and overflow handling across quotes, memories and reminders. Browser checks cover live deadlines, completed reminders, draft preservation and Incognito. See [Workbench usage](USER_GUIDE.md#reuse-text-and-schedule-reminders).

### Reusable skills and related coverage

- [x] Workbench skills inspired by [Hermes skill documents](https://github.com/NousResearch/hermes-agent/blob/main/tools/skills_tool.py). Create, edit, delete and export local instructions. Import a single Markdown file, fill in named fields, and insert into a draft. Browser and Windows profiles are separate. No automatic loading or execution.
- [x] Opt-in memory inspired by [Hermes memory tools](https://github.com/NousResearch/hermes-agent/blob/main/tools/memory_tool.py). Save reviewed answer excerpts or personal notes, edit, forget and insert individual notes into a draft. Storage is profile-local and separate from chat history. No automatic injection or access in Incognito. Browser fixtures at 320 and 1440 pixels verify persistence, manual recall, deletion and absence from unrelated requests against the loopback server.
- [x] Scheduled prompts in the Workbench tools menu and command palette. One-time, daily and weekly local reminders with a due count, explicit draft review, completion and cancellation. A missed series surfaces once, following the [Hermes catch-up approach](https://github.com/NousResearch/hermes-agent/blob/main/cron/missed_runs.py). The user decides when to send and when to advance. No provider calls, files, approvals or model choices are scheduled. Browser tests use synthetic overdue reminders at 320 and 1440 pixels, including Incognito and storage deletion.
- [ ] Hermes Agent workflows still need background scheduling with bounded execution and fresh consent, session recovery, skill discovery and reviewed supporting resources.
- [ ] Paseo desktop workflows still need isolated worktrees, provider sessions and persistent project permissions with renewed consent. Keep remote control and mobile apps excluded.
- [ ] Magnitude local inference still needs broader hardware verification. Browser actions need explicit review, lifecycle tracking, interruption and replay.

### Team activity

- [x] Show elapsed time, completed agents including the lead, review pauses and a filterable event list for chat and project teams. Activity uses status changes only and stays in memory.
- [ ] Recover interrupted tasks and add durable project sessions with fresh approvals.

### Active conversations

- [x] Search the displayed conversation locally, jump to a question or answer, and quote selected text or a full response in a draft. Completed turns show the answering model when available. No additional history or provider calls.
- [ ] Continue the redesign with editor and model setup.

### Project editor navigation

- [x] Find literal text across open tabs, including drafts, with case matching and keyboard navigation. Jump to an open file or line without additional file reads.
- [ ] Search unopened files with explicit folder approval and show results alongside changes.

### Home hero animation

The gold ring animates in place in the Home hero. The static SVG is a fallback only. The browser handoff test checks that it disappears once the canvas is visible. The navbar stays text-only at every scroll position. There is no entrance or travel transition. Reduced motion and forced colors keep a still mark.

### Workbench start and template library

- [x] Add prompt previews to the desktop start screen and compact starters on narrow screens. Browse twelve templates, search their full text and append to the draft from the command palette. No provider call on insertion.
- [ ] Extend the redesign to active conversations, agent progress, project editor and model setup.

### Local team review checkpoint

- [x] Pause a folder-free Windows chat team after review, then redirect or stop before synthesis. The local process holds a single-use decision for three minutes. No extra model call or persistent checkpoint.
- [x] Pause project teams before lead work. Filter excerpts, redirect, stop, or downgrade a build to a read-only plan. Recheck folder validity and keep native approvals. The choice applies to this run only.
- [x] Resume completed chat reviews after restart through a user-downloaded JSON checkpoint. Preview the selected excerpts, edit the direction and dispatch only the pinned local lead. No project access or automatic persistence.
- [ ] Restore interrupted reviewer tasks and project sessions with renewed permissions.

### Reusable local team assignments

Windows team setup includes four templates and explicit JSON task import, preview and export. Applying a template cannot grant folder access or increase concurrency. Running agent state is not checkpointed.

### Workbench command palette

Search loaded conversation titles before messages and launch tools from the keyboard. Incognito excludes history. Inspired by Paseo workspace search. No new persisted index.

Remaining coverage to verify and implement in batches
- Paseo desktop sessions, pause and redirect, isolated worktrees, providers, diffs and terminal workflows. Exclude remote control and mobile apps.
- Magnitude local inference and browser workflows, including action review and replay.
- Hermes Agent durable memory, skills, scheduling, delegation and recovery.
- Workbench, editor, model setup and website design across input modes and themes.

### Workbench controls and landing artwork

Workbench keeps model search and actions visible while results scroll. Team assignments come before optional Memory and GPU controls. Empty chat keeps setup actions without repeating instructions.

### Integrated project editor

Workbench has a file explorer, tabbed editor, draft and agent change review, static preview, and Windows-only project saves, terminal and local site preview. Browser sessions use client-side file copies and downloads. Project actions share the desktop folder checks and native approval path. The editor never submits prompts.

The Windows browser test uses a temporary folder and scripted native choices with real local HTTP endpoints, file reads and writes, Node output, cancellation and a loopback development site. It also checks the browser-only editor at mobile width. Native dialog clicks, arbitrary interactive shells and full framework compatibility are outside this check.

### Chat teams and returning from model selection

Windows Workbench supports a local chat team without project access. The chat workflow rejects project tools, CLI requests and attachments. The lead's reply uses normal chat history rules. Adding a folder explicitly switches to project review with native approvals. GGUF loads from the picker or Models return to the draft when ready. Reopening a loaded GGUF offers Done.

A temporary Windows session ran a real SmolLM2 135M GGUF from SSD with two parallel slots, two subagents and a lead. Browser tests also cover switching to an approved project workflow, progress, draft preservation and the loaded model controls.

### Workbench model selection and team setup

The searchable menu includes local files, connected models and other cloud models with a connection action. Strict Zero Cost filters the list. Windows checks GGUF size and slot overhead against available RAM and Vulkan memory before replacing the chat engine. A GPU request asks for all layers on one adapter. RAM uses CPU and SSD retains automatic GPU fit. These are estimates. Drivers, model architecture and concurrent loads can change actual allocation.

Verified short SmolLM2 135M replies through the Windows Workbench UI on GTX 1650, RAM and SSD in a temporary profile. The 23.14 GB Qwen GGUF showed both insufficient memory warnings on this PC and offered SSD. Team setup opens before the native folder picker. A three-agent project test used scripted model decisions and approvals with two concurrent reviewers. No live paid provider calls.

### Workbench app checks and local reply recovery

Reproduced the 512-token failure on Windows with Qwen4-35B-A3B in SSD mode. Workbench had asked for 1,000 tokens. The local server now considers context space when allocating the requested output. Plain pinned GGUF replies retain matching, nonempty partial text with **Continue reply**. Continuation remains on the same model and uses a bounded excerpt. Structured outputs and tool calls keep the cutoff guard. A truncated subagent review now stops before the lead can build. Added a direct **Set up subagents** shortcut to the + menu. The harness preview now handles an empty query on Python 3.10 and explains where to choose a Windows project.

The installed app returned 1591 for 37 times 43 through Pi with one tool call and zero cloud calls. In the updated source Workbench, a small GGUF produced 1,000 tokens and a 619-token continuation. Its output was repetitive. Browser checks used disposable projects and scripted model responses for edit and CLI approvals. The separate descriptor-based file preview requires POSIX. Cloud adapters, update prompts and provider credentials were tested with fixtures.

### Live memory for local GGUF teams

Workbench streams machine and per-model memory readings during Windows project workflows. The pool tracks remaining assignments, credits measured usage against reservations and rechecks pressure at inference boundaries. It can resize the GPU fit target and switch Auto between resident and mapped loading. Shared servers cannot be reloaded during inference. This leaves the lead and Pi sessions intact.

Checked on Windows with two real GGUF processes under simulated memory pressure. The remaining worker moved from CPU and SSD to GPU and RAM and generated again. A three-agent browser run used real servers with scripted tool replies and disposable project files. Unit tests cover rising pressure, reusing released VRAM, shared turns and manual SSD. The narrow Workbench test covers live updates, missing counters and the final reading. Large-model throughput and multi-GPU migration have not been benchmarked.

### GPU sharing for local GGUF teams

Auto selects RAM or SSD at load time, balances CPU thread counts and uses per-device Vulkan fit targets for extra models. Windows dedicated-memory usage supplements the bundled runtime probe. Reservations are estimates. When several workers would exceed the available host budget, they wait for another model to unload. GPU startup failures retry on CPU from SSD. Manual placement and CPU-only controls remain available.

On a GTX 1650, two concurrent SmolLM2 GGUFs (135M and 360M) offloaded all layers in a diagnostic run. In a separate warm test with 80 output tokens per model, three paired runs had median wall times of 3.42 seconds on CPU and 0.80 seconds with GPU sharing. This excludes startup and does not predict performance for larger models.

### Parallel GGUF files for local subagents

Windows teams can now assign independent GGUF files in RAM or SSD mode alongside the active chat engine. The picker returns opaque model IDs. The project runner routes each agent to its selected server, shares matching sessions during concurrent use, checks combined estimated memory and releases worker processes. Existing file and command approval boundaries remain in place.

Verified simultaneous local inference on Windows with SmolLM2 135M resident and SmolLM2 360M mapped from disk, without Ollama. Checked per-agent mode selection and project approvals with scripted responses in a temporary folder. Large model combinations depend on hardware.

### Configurable local teams and live Workbench progress

Project workflows support one to six separate Pi sessions, a concurrency limit, individual local model selections and per-agent tasks. The lead runs after reviewers finish. Status events stream over the same local request. Project access stays read-only for subagents, and the lead has a separate action budget. GGUF supports one to six slots with memory checks.

Tested mixed model routing with fixtures, live progress with scripted Pi replies and an isolated project, and desktop/mobile layouts. Queueing inside external inference services is opaque to HALO.

### Larger model downloads and parallel coding workflows

The Windows RAM / SSD picker links to 17 pinned GGUF downloads, including seven new choices. Resident loading checks available memory. SSD mode maps weights. Optional dual slots support concurrent model calls. The project workflow uses two read-only Pi sessions and one lead, with host-enforced approval, file search, exclusive creation and per-agent activity. The hosted app explains where to access the Windows tools.

Checked the pinned file sizes and digests against Hugging Face metadata for all new parts. Tested both load modes with a small local GGUF and simultaneous requests. Tested Pi orchestration with scripted inference and temporary files. Large weights and GPU fit remain hardware-dependent.

### Faster Windows updates and simpler navigation

Home links to a blank Workbench. Settings separates chat help from advanced controls. Add models keeps manual IDs under Advanced setup.

Windows launches a small bundled updater from the verified staging folder. Older releases can still invoke the full executable with --apply-update. Both use independent extraction folders. Pi dependencies unpack once per session when a tool first runs, so opening HALO and installing updates skip that work.

### Project tools on Windows

The Workbench folder picker grants no automatic file reads. Each list, read, replacement and [developer command](HALO_PROJECTS.md) requires a native review. Project runs stay out of chat history. The host reports completed actions even on a later denial. Direct file edits check the reviewed contents before replacing a file. Approved test and build scripts run with the user's Windows permissions.

Source verification on Windows used a temporary folder and synthetic approvals with Qwen2.5 3B in Ollama. Pi listed the folder, read and edited a text file and ran the Node version command. The model incorrectly described the version check as an update, so the activity view includes actual command output and exit status. Separate checks exercised the native default denial, a sample npm test and build, and the Workbench with simulated engine replies at 390 and 1366 px.

### Local tools and the Workbench picker

Workbench offers RAM and SSD selection beside the prompt on Windows. The picker reuses the desktop engine and its existing download and model discovery controls. Loading a selected GGUF pins it while the picker stays open. Closing the picker cancels automatic selection. The hosted Workbench links to the Windows release under Attachments and tools.

The Tools button enables Pi for the request. Ollama uses native tools. For directly selected built-in text models, Pi requests one JSON action at a time through the desktop process. The host checks engine identity and owns inference. The calculator, approved text reader and search share a five-call limit with the [CLI commands](HALO_CLI.md#local-pi-agent). The command tool accepts stdin text and a fixed command name. Output stays in the tool session and the model can use it in the answer. The trace records command names. No general shell or model-selected paths are exposed.

Windows source checks include real Pi and command execution with simulated RAM and SSD inference at 390 and 1366 px, document and image regression fixtures, and live Qwen2.5 3B calls to `node --version` through Ollama and the installed llama.cpp SSD engine. Both live runs returned the exact version after two model calls and one command. The checks use synthetic prompts. Broader model compatibility, long-running tasks and GPU coverage remain open.

### Home, Workbench and model setup

Workbench shows a setup link before the first model is ready. Learn, Write and Code insert editable examples into an empty prompt. They never submit a request or change providers. The models screen puts download and connection actions above the two local engine options. The desktop version still requires a user action before downloading, scanning hardware or starting an engine.


### Large model downloads

The Windows SSD panel offers ten GGUF models independent of system memory. The pinned catalog in gguf_catalog.py lists repository revisions, LFS SHA-256 hashes and byte counts. Only the catalog name reaches the download endpoint. A native picker can change the destination for the session. The default library is under LocalEngine/GGUF. Pause retains partial files. Resume verifies completed shards and rehashes the prefix of the current one. A server that ignores byte ranges can restart that file.

HALO no longer imposes a loading or generation deadline on this path. The explicit stop action terminates only the owned SSD process and interrupts the local request. The 2,048-token context and 512-token reply ceiling still apply. Windows checks include a real paused and resumed SmolLM2 download, a CPU reply and interruption of a 35B generation. The largest catalog entries have verified release metadata but have not been run on this PC.

### Windows disk-backed GGUF

The installer stages the pinned llama.cpp b13171 CPU and Vulkan server subset. The build checks the archive and each launch checks the installed file set. See ssd_engine.py, ram_engine.py, providers.py and tools/stage_llama.py. The desktop-only control accepts a rediscovered file ID or opens a native picker. Paths and per-process tokens stay outside the Workbench. File IDs use location, size and modification time. Only open trusted weights.

**Add models → Run from SSD** uses lazy mapping, one inference slot, CPU experts and automatic layer placement or CPU only. Windows manages page residency. Stop the resident engine before opening a mapped model. The separate SSD provider shares the local execution lock and pins the selected alias. Run the installer to add these libraries.

On the same laptop where the resident plan rejected the 35B model, a two-shard Qwen4 35B A3B IQ2_XXS (23,139,428,832 bytes) returned 21 for 17 + 4 through the Workbench with zero cloud calls. LFM3 Q8 returned 4 for 2 + 2 in CPU-only mode. These checks cover short text generation. Tools, images, long contexts and Kimi K3 remain unverified.


### Windows setup and in-app downloads

The per-user installer offers Ollama by default when missing. It checks the default location, PATH and Ollama’s registered install folder. The installer downloads the upstream v0.40.22 Windows setup, requires its pinned SHA-256 and offers a way back to skip it on failure. An existing installation remains separate. The portable updater only updates HALO.exe. WebView2 remains a prerequisite that setup can supply.

Desktop exposes **Add models → Download model** and per-card download actions for eight allowlisted local tags. A hardware scan is optional. The picker can start Ollama from the default Windows location over a desktop-only action. The existing loopback pull manager still checks storage, accepts one transfer at a time, supports cancellation and refreshes inventory. Model selection in Workbench remains explicit. Hosted HALO offers the setup guide.

The regular Windows smoke test skips the optional 2 GB dependency. Run the desktop workflow manually with **test_ollama** to exercise clean Ollama setup, a Gemma 3 270M pull and inventory verification on a disposable runner. See [Windows quick start](USER_GUIDE.md#windows-quick-start).

### GPU acceleration and Windows measurements

The bundled Magnitude service now uses automatic device selection by default. On Windows laptops with AMD Radeon and NVIDIA adapters, HALO restricts Vulkan discovery to the NVIDIA driver for the private process. This avoids the repeated incomplete enumeration seen with both drivers on the test laptop. No global driver setting is changed. **Start with CPU only** uses the original device configuration. No CUDA runtime is bundled.

**Run in RAM** shows the selected device and estimated memory. After a reply, Refresh shows the ready instance’s model, compute, context and auxiliary allocations summed separately for system RAM and GPU memory. These are engine allocations, not total process or device usage. Resident eligibility still requires compatible installed files, a fitting plan and free system memory with headroom.

On an AMD Ryzen 5 3550H laptop with a GTX 1650, the native Windows Vulkan test returned 23 for 14 + 9 using LFM3 1.7B Q8. The first GPU request took 316 seconds including preparation, so the GPU response deadline is now 15 minutes. The 35B model exceeded the available VRAM plan even with a 4,096-token context. Magnitude rejected the installed DeepSeek R1 7B architecture. The installed v0.3.127 app ran it locally through Ollama with a 2,048-token context and returned 42 for 23 + 19. Ollama reported a 55% CPU and 45% GPU split. Other GPU families remain unverified.

### Earlier Windows installer and private RAM engine

The Windows workflow builds a per-user Inno Setup installer alongside the portable EXE. The installer packages the pinned Magnitude 0.3.29 native CPU service, planner and VC runtime. It verifies the archive and extracted files and carries upstream license texts in third-party notices. No service, model weights, cloud keys or Magnitude desktop application ship. Use the installer for engine revisions. The EXE updater preserves its existing size limit.

Desktop starts an owned process only on request. The process binds an ephemeral loopback port, requires a per-launch capability and exits on parent pipe closure. Discovery intersects local files, resident plans, memory headroom and the servable list before using the existing Magnitude provider. Desktop limits custom discovery to a native folder choice. The optional starter download is explicit, size-capped and SHA-256 checked. Hosted clients cannot control the engine.

Windows source Workbench with the staged engine reused an existing LFM3 1.7B Q8 file, estimated 3.5 GiB and returned 21 for 17 + 4 with zero cloud calls. The larger model on the same PC exceeded free memory and was excluded. At this checkpoint the full starter transfer, GPU acceleration, very large live generations and physical installation had not been tested. The workflow checks installation and uninstall on a disposable Windows runner. See the [user guide](USER_GUIDE.md#run-a-model-in-ram-on-windows).

### Earlier Magnitude adapter and performance audit

Desktop and the source server use the Python adapter in `providers.py`. The standalone CLI uses the same loopback API directly. With Magnitude 0.3.26 running on Windows, HALO found three eligible entries. A live CPU run used Liquid LFM3 1.7B Q8 with 1.7 GB of weights reported in system RAM. CLI direct and Smart returned 20 for 12 + 8. The local Workbench and Python relay returned 21 for 17 + 4. All reported zero cloud calls. GPU and SSD placement were not tested. Local IDs can be checked against the active inventory, but they provide no verified weight digest.

The adapter checks exact IDs and known local owners, rejects redirects, caps responses, and requests JSON mode only when declared. Magnitude stays outside Pi, images, cloud credentials and version-based learning. The router schedules local engines sequentially to avoid concurrent local loads. The hosted website does not probe loopback. See the [CLI setup](HALO_CLI.md#magnitude).

Audit against `472c498` removed redundant picker scans, router snapshots, duplicate pool rendering and repeated prompt text. The Smart solve prompt for “What is 12 plus 8? Give just the number.” fell from 728 to 440 UTF-8 bytes. The plan prompt for “Explain how RAM works. ” repeated 50 times fell from 3,043 to 1,662 bytes. These are input sizes, not throughput benchmarks. Initial loading and CPU generation were the dominant delays on the tested computer. The existing inference engine handles native computation. The audit found no duplicate tracked files to remove.


**Product direction:** HALO is an everyday AI assistant with direct local or cloud chat, Smart routing and visible model choices. Coding help, learning, writing and everyday questions are primary; attachments, usage controls and developer diagnostics are optional. The Windows document editor is not a general repo-editing agent.

### Windows exit handling and Smart routing

Windows asks before closing during an active model or Pi request. The default keeps HALO open. Idle closes, system shutdown and the updater's installation step proceed normally. The guard covers the server request lock, so it cannot prevent forced termination or a close between stages. WebView2 gets one reload per window after a renderer exit. This restores the page without resending prompts. Unsaved page state may be lost. The rotating `%LOCALAPPDATA%\Relay\desktop.log` records startup, close reason, cancellation, update state, renderer failures and window-loop exit. These lifecycle events exclude prompts, model responses and keys.

Smart counts eligible local Ollama aliases once by resolved tag or verified digest. An explicit model choice stays exact. Qwen 2.5 uses structured stage output on the Python relay. Plain replies stay free-form. Simple assessments now compare the requested answer directly with the candidate. Planned steps retain their criteria.

Windows source smoke tests used an isolated WebView2 profile, a separate loopback port, Local only and Strict Zero Cost. Qwen 2.5 3B returned 21 for 13 + 8. Qwen 3 4B answered 12 + 7 and identified the outer and inner colors of a primary rainbow. Qwen 2.5 accepted both on the first assessment after the prompt change. Earlier runs showed that a reviewer can reject a correct answer or accept a wrong one. Model assessment is not fact verification. The native close test kept an active request alive, and a simulated renderer exit restored a responsive Workbench. Three passes through the homepage links did not reproduce the earlier unexplained exit. The previous build did not log its Windows close reason. Test release artifacts separately from the source smoke test.

### Recovered worktree changes

The reasoning effort page now imports local [benchmark JSON](BENCHMARK_DATA.md) for session-only comparisons. Routing ignores imported data. The provider hint migration expands the four-character constraint to include letters, digits, underscores and hyphens. Existing databases require the migration before those new suffixes can be saved.

### Local Pi execution

Windows Workbench accepts `/agent PROMPT` and the CLI accepts `halo run --agent "PROMPT"`. Both opt into fresh local-only Pi stages. The hosted Workbench rejects the command before dispatch. The source Workbench uses the existing Pi preview flag. CLI package staging includes Pi, with npm publication still pending.

The [shared router](../web/general-workflow.js) owns direct pins, Smart selection, step dependencies, validation, assessment and continuation. [Pi](../tools/pi-harness/agent.mjs) owns a fresh tool loop per stage attempt. Pi can calculate and, for selected text, read a bounded section or search for a literal string. The loop has a 120-second deadline, a 16 KiB prompt cap, 32 KiB serialized message cap, six model calls and five tool calls per attempt. The router's 36-attempt ceiling still applies across a run. Each stage receives its own copy of the selected inputs and completed dependency handoffs. Tool transcripts stay within the attempt. Models cannot choose filesystem paths, run shells, browse or approve changes.

The [CLI](HALO_CLI.md#local-pi-agent) can combine one selected image and one text file. Desktop accepts an image with `/agent` or selected text, including extracted PDF pages, through the Local Pi agent radio button. Source mode stays local to the tab. Attachment runs omit prior chat turns and history. PNG, JPEG and WebP input is capped at 2 MiB outside the serialized message limit. Images go to local models declaring both tools and vision. Text is capped at 12,000 UTF-8 bytes with page and document labels included. Direct document replies and Smart solve stages require an actual document tool call. These checks establish access, not answer accuracy. The existing document review flow is separate.

Offline fixtures exercise native tool results, digest drift, limits, cancellation, direct and Smart runs, and switching models after an interrupted dependency. The browser endpoint fixture checks the local Python bridge and the real Pi process against a simulated Ollama service. Windows Desktop v0.3.121 passed live WebView2 checks with Local only and Strict Zero Cost. Qwen 2.5 3B answered a direct prompt and called Pi’s calculator once for 347 × 29. Smart used Qwen 2.5 3B to answer and Qwen 3 4B to assess. The active close prompt kept a running request alive and a simulated renderer exit restored the model picker. The original unexplained exit remains unattributed.

The same build rejected a document read when Qwen 2.5 supplied a made-up filename and an out-of-range offset. Pi now gives the model an explicit first read at offset zero and the last valid Unicode character index. It rejects extra arguments and out-of-range reads before sending a tool result. The updated local harness repeatedly retrieved a synthetic Markdown reference using a real document tool call. These checks cover specific local models and prompts. Cloud, image input and npm distribution need separate verification.

### Smart routing CLI

Plain CLI tasks connect directly to local Ollama on loopback and start the installed service when the port is closed. Interactive runs ask the user to choose Smart routing or an eligible model. Scripts select a mode explicitly, and `halo help` lists commands and local models. With `--hosted`, approved cloud recipients can use a provider key from the environment or a hidden, run-only terminal prompt through the hosted relay. Approved project roots continue to use the local HALO relay. The npm package bundles the same CLI and shared router as the Windows CLI ZIP.

The saved-connection CLI pilot is implemented in source and disabled by default. `halo run --saved-connection --model PROVIDER:MODEL --allow-cloud PROVIDER:MODEL "Prompt"` requests one direct text reply after browser approval. Production activation requires [applying the pairing migration and enabling the flag](windows-saved-connection-decision.md#before-any-cli-rollout). A live disposable-account check and the npm release for the pilot are pending.

The [CLI](HALO_CLI.md) uses the existing Workbench router and local relay. A bare `halo run "task"` discovers eligible installed local models. `--model` pins the run, while an interactive Smart run accepts `/model` to change upcoming stages. Offline fixtures compare direct and Smart requests, routing decisions and token accounting. POSIX end-to-end coverage checks root approval and excerpt bounds. Plain tasks use the same runner without a source requirement. Citation validation applies only when a run includes approved excerpts. Windows accepts excerpts through stdin. Live provider quality and physical Windows use require separate verification.

### Smart assignment selection

Workbench and CLI share [per-step assignment](SMART_ASSIGNMENTS.md). Short ordered text requests can skip a model planning call. Otherwise the planner proposes up to five steps, skill labels and earlier dependencies. The router uses eligible candidates, per-model preferences and narrow sample results. For ties, high-effort items use prompt fit and available answer-format evidence within local and cloud slots. The normal price and opt-in history order still applies for other ties. Direct and manual pins, Pi eligibility, local-only, Strict Zero Cost, token and cost checks still apply.

A live synthetic run through the shared router and Python providers assigned seat extraction to local Qwen3 4B and multiplication to Gemini 3.5 Flash-Lite. Qwen combined the results into the correct $360 answer. It used four cloud calls including reviews, with 838 reported cloud tokens. A second live run through the source CLI and an isolated loopback relay got 18 seats at $12 each correct ($216) in six successful calls, using 847 cloud tokens. Offline tests cover approval, limits, pinning, CLI parity, skill selection and a Workbench preference change. These observations cover text only. Keep new model profiles tied to documented probes or explicit preferences.

### Parallel Smart solves

The shared router can dispatch up to two independent text solves on distinct eligible providers. It checks outstanding reservations before the second dispatch and drains both calls before serial reviews. The loopback relay advertises `parallel_solves`. Its per-pair header allows a second provider under the same desktop busy lock. Older relays stay sequential. See [parallel text steps](SMART_ASSIGNMENTS.md#parallel-text-steps).

A synthetic live source CLI run against an isolated loopback relay measured 1.094 seconds of overlapping provider calls. Local Qwen3 4B extracted Iris and Gemini 3.5 Flash-Lite calculated $168 for 14 tickets at $12 each. All six stages completed with 804 reported cloud tokens. This measures one pair of requests, with no general speed claim. Offline fixtures cover admission, failure and retry order, review dependencies, provider locks and CLI compatibility. The browser fixture checks preflight and progress attribution with mocked responses.

### Smart continuation

Adaptive Smart routing can restart an interrupted stage on another eligible model for both short questions and planned tasks. A reviewer switch preserves the completed candidate. The trace distinguishes a separate reviewer from the original solver checking its own answer. If all eligible reviews fail, HALO keeps the run partial. Quick greetings stay within their local pair. The router keeps completed dependency handoffs, drops truncated text before validation and records the cause of the switch. The replacement must pass the same recipient, privacy, context, request, token and cost checks. A skipped context check sends no request. Reported usage still counts. Missing cloud usage blocks later cloud calls, even after a rate limit. An OpenRouter throttle stops the run. Direct and manual pins stay fixed.

The adapters recognize Ollama completion reason `length`, OpenAI-compatible finish reason `length`, Gemini `MAX_TOKENS` and Anthropic `max_tokens`. OpenAI and Groq HTTP 400 responses require the exact `context_length_exceeded` code. Supported cloud routes except OpenRouter treat upstream HTTP 429 as a rate or quota limit. Error prose alone cannot establish these signals.

Offline router, CLI, relay and Workbench fixtures exercise these paths. In a live Windows source Workbench run, Qwen 3 4B hit its 32-token review limit and Qwen 2.5 3B checked its own answer. In a separate live test of the shared router and Python adapters, OpenRouter Auto Free answered a synthetic seating question, local Qwen 2.5 hit its review limit and Gemini 3.5 Flash-Lite completed the review. A second scenario stopped with a partial result when the two-call cloud allowance was spent. These tests did not exercise the packaged desktop UI or the hosted relay. This works within one run, without persistent recovery or replay of Pi or browser actions. The Windows CLI ZIP includes the shared router. The saved-connection pilot remains disabled and npm publication is pending.

### Capability evidence in Workbench

The model picker and Harness readiness view use the shared registry in `web/harness-capabilities.js`. Fresh exact OpenRouter catalogue records can declare tools, image input and structured output. The picker reports routing constraints and effective context limits. A recent matching answer can verify the answer-format contract only. Local version evidence is limited to the digest supplied by the runtime. These labels make no provider calls. Direct and Smart behavior are covered by offline routing and Workbench browser fixtures. Live tool, vision and cross-model qualification remain open.

### Delivery baseline before capability evidence

| Surface | Verified baseline | What still needs checking |
| --- | --- | --- |
| GitHub `main` | [`5a01175`](https://github.com/Adhyan-25/HALO/commit/5a01175b4fc840e4361562c279301551ddc85731) consolidated the historical plans. | Resolve the remote tip before starting work. |
| Windows portable app | [v0.3.98](https://github.com/Adhyan-25/HALO/releases/tag/desktop-v0.3.98) published the EXE, checksum and notices from that SHA. | Physical-device smoke testing is separate. |
| GitHub Pages | [Static preview at `4f17b33`](https://github.com/Adhyan-25/HALO/actions/runs/48741373247). | Web path changes trigger a new preview. |
| Production website | [Vercel deployment at `5a01175`](https://vercel.com/adhyan-25/halo/9QjW49dVhuHuLqp43ndD6KknTxJB) served the production alias. | Resolve the public alias and compare its SHA with each new desktop release. |

### Feature status and evidence

| Scope | Status | Verification and limits |
| --- | --- | --- |
| Workbench chat, model picker, routing and usage | **Implemented** in the release-baseline source. | A pinned model answers directly; Smart routing uses eligible configured models and reports what ran. Its assessment prefers another eligible model priced at least as high as the one that answered (never a cheaper one), within the same allowances, Strict Zero Cost and local-only rules; otherwise the answering model checks itself and the step says "Same model assessment" ([general-workflow test](../tests/general-workflow.test.cjs), mocked models only). Favorites switch the next reply, not an active request, and do not start a new chat. Tests: [model mode](../tests/browser_workbench_model_mode.py), [configured picker](../tests/browser_configured_model_picker.py), [usage report](../tests/browser_usage_report.py). These do not establish live provider performance, charges, or external quotas. |
| Chat history, editing and Incognito | **Implemented**, with fixture proof. | Saved chat pin/rename/delete, active-prompt edit branching and explicit bulk deletion are distinct. [Browser privacy test](../tests/browser_workbench_chat_privacy.py) checks a temporary SQLite database and browser storage. Incognito prevents HALO history, not a cloud provider's retention; deployment permissions are unchanged. |
| Attachments | **Implemented**, with setup and provider bounds. | [Source mode](HALO_SOURCE_ATTACHMENTS.md): up to six TXT/Markdown/searchable PDFs, matching excerpts with citations; no model call or OCR. Files are not required for chat. Single TXT/MD analysis may use an explicitly selected model; image questions require an eligible connected Gemini model and confirmation. [Text/browser tests](../tests/browser_workbench_documents.py) and the [real PDF worker fixture](../tests/browser_workbench_pdf_source.py) use synthetic files. |
| Windows document editing (#109) | **Shipped** in v0.3.90; physical hardware validation open. | One UTF-8 TXT or Markdown attachment, **up to 2 KB**, explicit edit and explicit download of a new copy. No overwrite, chat history, or Windows cloud-model path. Eligible local models use bounded Pi tools; exact Qwen3 4B uses a guided local edit, **not** verified native Pi tool calling. Browser-to-worker [endpoint fixture](../tests/browser_pi_document_endpoint.py) checks the reviewed edit with simulated Ollama. There is no claim that a live model completed the shipped flow. |
| OpenRouter limit guidance (#110) | **Shipped on Windows v0.3.91** and fixture-tested; hosted deployment parity unverified. | Shows a rate-limit notice and wait information if OpenRouter sends a usable value. Existing eligible local choices remain explicit. No automatic retry around the limit, key rotation, paid fallback, or Strict Zero Cost exception. Evidence: [server](../tests/test_openrouter_throttle.py), [hosted adapter](../tests/openrouter-throttle.test.cjs), [browser](../tests/browser_openrouter_throttle.py). |
| General-assistant cleanup (#111) | **Shipped on Windows v0.3.92** and fixture-tested; hosted production parity unverified. | Removed illustrative budget/benchmark marketing and repeated routing copy. The TV simulator opens on demand or by deep link. Real budget/usage and comparison tools remain; compatibility is an optional developer tool. Evidence: [product focus](../tests/browser_product_focus.py), [mobile fold](../tests/browser_mobile_home_fold.py), [TV animation](../tests/browser_console_stream.py), [general-chat entrypoints](../tests/browser_general_assistant_positioning.py); 20 phone/desktop fixture cases. |
| Local model discovery and publisher labels | **Partly implemented**. | Windows Desktop chat recognizes two reviewed Dolphin and Huihui tag and manifest combinations. Unmatched versions keep their ordinary tag. This is separate from starter-model downloads and the read-only inventory. User-entered labels do not change Smart routing; there is no dedicated Incognito model suggestion. See [community model boundaries](HALO_COMMUNITY_MODELS.md) and [inventory tests](../tests/test_local_model_inventory.py). |
| Project editing, Pi adapters and plugins | **Preview / planned**, not a full shipped feature. | [Approved POSIX Project roots](HALO_PROJECTS.md) are read-only. [Pi harness fixtures](../tools/pi-harness/README.md) exercise a bounded tool loop. [Patch replay](HALO_PATCH_REPLAY.md) needs explicit operator approval of an exact diff and stages it only in a separate scratch tree. General Git writes, a named-test sandbox, Windows native folder editing, cross-model tool handoffs, and Codex/Claude Code plugins are not shipped. Planned text assignments may use cross-model handoffs as described above. |
| Hosted accounts and desktop key access | **Partly implemented**, live setup and validation are separate. | Hosted signup, recovery, roles and an encrypted vault have versioned source; the maintainer must verify current deployed configuration and recipient delivery. Windows Credential Manager is separate from the hosted vault. Native account-to-vault authorization and copying saved account keys are not part of this baseline. See [account setup](ACCOUNT_SETUP.md). |

### Start and verify

- Workbench and shared UI: [web/workbench.html](../web/workbench.html), [web/app.js](../web/app.js), [web/general-workflow.js](../web/general-workflow.js). Local server/provider transport: [app.py](../app.py), [providers.py](../providers.py). Hosted relay: [api/relay.mjs](../api/relay.mjs). Check the relevant counterparts before changing an API, provider or privacy boundary.
- Python 3.10+, Node 22, and Git: install locked deps with `npm ci --ignore-scripts`, stage the browser PDF worker with `npm run stage:pdf`, and run `python app.py --port 8765`. Use the optional `RELAY_DATA_DIR` setting and a separate browser profile for isolated fixtures. No provider secrets are needed to start the UI or run synthetic tests. See [README run/build instructions](USER_GUIDE.md#run-or-build-from-source).
- Core QA: from the root run `python -m unittest discover -s tests -p 'test_*.py'` and `node --test tests/*.test.cjs`. For browser suites use `python -m pip install playwright` and `python -m playwright install chromium` in a virtual environment. If a fixture assumes the repository root or a free port, follow its docstring; do not stop a real service for a test.
- Pi tests: `npm ci --prefix tools/pi-harness --ignore-scripts`, then `npm test --prefix tools/pi-harness`. The optional full endpoint test redirects the test sidecar to an ephemeral local fixture port. The production [Windows workflow](../.github/workflows/desktop.yml) packages the Pi runtime; a basic local build and a published release are not interchangeable.
- Start owner-directed work from current `main`, run the affected local/browser checks, and report the tested commit and any limitations. Commit and push focused changes directly to `main`; use a feature branch or PR only when the owner requests one.

### Next actions and owners

1. **Windows tester + maintainer:** On an installed published release, test one small disposable Markdown edit with a supported local model. Verify no overwrite or history, correct model label and an intentional download. Separately check the guided Qwen path and in-app updater. Report platform, version, exact model/tag and result, not file contents.
2. **Maintainer:** Confirm the Windows artifact and Vercel production deployment against their SHAs and independently check the GitHub Pages preview. Verify guest chat, manual free-route rate-limit behavior, and hosted account/signup/recovery only with approved non-personal test data; use [account setup](ACCOUNT_SETUP.md), not copied production credentials.
3. **Owner-directed feature work:** Take one item from the [remaining roadmap](HALO_FEATURE_ROADMAP.md), start from current `main`, and commit/push directly unless the owner asks for a branch or PR. Prioritize safe project permissions and honest direct model support. Keep approval/diff review, incognito persistence, Strict Zero Cost and local-only boundaries intact.

## Historical implementation notes

The older entries below document work as it was tested at the time; they do not describe the current release, live service configuration, or repository rules.
Original plans and design specs are preserved in [one archive](ARCHIVED_IMPLEMENTATION_DESIGNS.md).

## Task 01 — Dynamic model catalogue and free-cloud discovery

### Starting point

- The Workbench already shared one `MODELS` registry across the browser and desktop. It supported primary and fallback selection, search, basic filters, model details, manually entered IDs, provider key onboarding and installed Ollama discovery.
- Python and Vercel already forwarded OpenRouter inference to a fixed provider URL. Their model ID validators rejected OpenRouter's leading-tilde aliases. The registry contained one bundled OpenRouter router entry and did not refresh public metadata.
- The working tree and staged diff were clean before the task.

### Implemented

- The existing picker merges text chat entries from [OpenRouter's public models endpoint](https://openrouter.ai/docs/api/api-reference/models/list-all-models-and-their-properties) into `MODELS` under the OpenRouter provider namespace. Direct providers and manually configured IDs retain their own metadata. Selected or configured discovered IDs survive a refresh that removes their metadata.
- The shared Workbench fetches on picker open and supports manual refresh. The request omits credentials, sends no prompts and uses a six-second timeout. One snapshot in the existing browser storage is fresh for six hours. A failed refresh preserves the last good snapshot and marks it stale. The bundled registry is the first-use offline fallback.
- Model details and comparison show source, refresh time, listing date, availability, token limits, modalities, supported parameters and price units. Search, sort and filters use the same picker for both slots. Compare accepts up to three entries.
- HALO reports zero text token rates separately from verified free text. The latter requires fresh metadata with explicit zero input, output, request and basic cache charges, no nonzero or unrecognized published charges, and no conditional pricing overrides. The [OpenRouter model schema](https://github.com/OpenRouterTeam/docs/blob/main/guides/overview/models.mdx) distinguishes token, request and conditional prices. Actual endpoint and account terms can vary.
- OpenRouter aliases with a leading tilde pass the scoped model ID check in both adapters. Browsing needs no setup. Real use still follows the existing provider key form and retains existing routing and billing estimate behavior.

### Verification

- `node --test tests/*.test.cjs` passed all 42 tests.
- `python -m unittest discover -s tests -p 'test_*.py'` passed all 40 tests. The local model download test intentionally logged its mocked disk-full failure.
- `node --check` passed for `web/model-catalogue.js`, `web/app.js`, `web/task-routing-ui.js` and `api/relay.mjs`. `python -m py_compile app.py providers.py` and `git diff --check` passed.
- A local Edge smoke check using Playwright passed with mocked catalogue data. It covered anonymous browsing, verified-free and zero-rate filters, context sorting, comparison, existing key onboarding, custom selection across reloads, stale cache after a failed refresh and simulator selection. It observed zero inference requests. The page also logged pre-existing console messages for the blocked inline loading script and missing local wordmark.
- A second Edge smoke check cleared the isolated browser profile's saved catalogue, blocked the catalogue request, then ran a General task through the bundled simulator without any extra input. It passed without an inference request.
- `python tools/build_desktop.py` passed in an isolated Windows source copy with the existing desktop virtual environment. It produced a 12.7 MiB `HALO.exe`. The archive contained the catalogue script and Workbench, and the SHA-256 matched the generated manifest. The Edge checks exercised the shared Workbench served from source.

### Boundaries

Only public OpenRouter text chat metadata is discovered. Account limits, uptime, billing terms, direct-provider prices, subscriptions and multimodal execution are outside this task. Catalogue prices do not alter the routing budget. OpenRouter key linking changes are deferred to Task 01A. No billing changes, live inference, deployment, release, migration, commit or push was performed.

## Task 01A — Free Cloud suggestion and OpenRouter onboarding

### Verified starting point

- The working tree already contained uncommitted Task 01 catalogue changes, including the shared picker, anonymous metadata refresh, a verified-free filter, model limits, and a bundled `openrouter/free` entry. The existing modal opened for locked providers. Both relays already supported OpenRouter text inference.
- The generic key form offered plaintext browser persistence and a live completion for connection checks. Neither relay validated a key with OpenRouter metadata or enforced a strict zero-cost policy. Both workflows already tracked per-run cloud attempts and token use.

### Changes

- Free Cloud reuses the provider dialog. Unconnected users can dismiss it with Escape, connect with a masked key, then select Auto Free or a compatible catalogue variant. Existing connections skip the prompt. OpenRouter keys are session-only, and the form distinguishes validated, saved and validation unavailable. The old local-storage key moves to the active session when read.
- Both relays validate against [GET /api/v1/key](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key), without a completion. They return a status only. A rejected key does not replace the current key. A temporary metadata outage can save an unverified key for the current session. No remaining account-wide free quota is inferred from spend or key metadata.
- Free Cloud selection enables Strict Zero Cost in Settings. The workflows screen out paid candidates, and both relays independently enforce the policy for each request. Auto Free relies on [OpenRouter's free router contract](https://openrouter.ai/openrouter/free). Specific models require canonical `:free` IDs and complete zero pricing in fresh public metadata, including request and cache rates. The relay sends one model with a [zero provider price ceiling](https://openrouter.ai/docs/guides/routing/provider-selection), disables web search and file processing, and rejects caller-supplied add-ons or fallback models. The retired direct run endpoints return users to the shared Workbench router.
- The dialog shows policy checked December 8, 2026, based on [OpenRouter pricing](https://openrouter.ai/pricing), [limits](https://openrouter.ai/docs/api-reference/limits) and the [free-model collection](https://openrouter.ai/collections/free-models). HALO's usage panel distinguishes observed attempts and tokens from provider request quota and account credits.

### Verification

- `node --test tests/*.test.cjs` passed 46 tests. `python -m unittest discover -s tests -p 'test_*.py'` passed 44 tests. The existing Python suite emitted its expected mocked disk-full log.
- `node --check` passed for `web/app.js`, `web/general-workflow.js`, `web/model-catalogue.js` and `api/relay.mjs`. `python -m py_compile app.py providers.py` and `git diff --check` passed.
- Headless Edge smoke checks against the shared Workbench served locally passed with mocked local and hosted runtime metadata. They covered opening Free Cloud, Escape, official link targets, specific model context and output limits, metadata validation, session storage, connected bypass, replacement during validation outage, and disconnect. The passing flows made no inference requests. The native WebView was not exercised separately.
- `python tools/build_desktop.py` passed in a disposable Windows source copy using the existing desktop virtual environment. The 12.8 MiB package matched its SHA-256 manifest, and its bundled Workbench and JavaScript matched the onboarding source assets.

### Scope and limitations

A real account is only needed to use OpenRouter. OAuth/PKCE and HALO sign-in and syncing were left out. Account/desktop credential persistence is deferred to Tasks 14 and 14A. Other providers retain their existing connection behavior outside Strict Zero Cost. Specific free models with incomplete pricing are excluded, so Auto Free can be the only option. No live inference, billing, deployment, release, remote migration, commit or push was performed.

## Task 14 — HALO accounts

### Starting point and scope

- The current tree already supported anonymous Workbench use, local desktop history and provider key connections. It had no HALO auth or account sessions, user schema, or Supabase configuration. The connected Supabase project inventory was empty and Vercel reported no project integrations in its listing. Task 01 and Task 01A changes were present in the working tree.
- The new account page supports registration, typed email verification, password sign-in and reset, a display name, logout, and password-confirmed deletion. Vercel runs the pinned Supabase SDK in its account function. Supabase Auth remains the authority for verified emails, passwords, sessions and rate limits. Cookies are HttpOnly, Secure, SameSite Strict and host-only. Account requests require an exact allowed origin, and profile access uses the verified Supabase identity and row-level security.
- Desktop opens the official account page in the system browser by default. Owners can override or disable the handoff with `HALO_ACCOUNT_ORIGIN`. The guest Workbench remains available without signing in. The Vercel page also supports this guest state. Account sessions, passwords, and server keys stay out of the desktop runtime.
- Added one versioned profile migration, local code templates, a safe environment example and owner setup for the Free plan. Prompt/history sync is off. Provider-key sync and owner admin are handled in Tasks 14A and 14B below.

### Verification

- `npm ci --ignore-scripts --no-audit --no-fund` installed the pinned server SDK and test-only Postgres dependency. `node --test tests/*.test.cjs` passed 56 tests, covering the SDK with mocked upstream calls and actual profile isolation and deletion cascade in disposable Postgres.
- `python -m unittest discover -s tests -p 'test_*.py'` passed 47 tests, including guest account entry, origin checks and the desktop browser handoff. The existing disk failure test logged its expected mocked error.
- `node --check api/account.mjs`, `node --check web/account.js`, `python -m py_compile app.py`, Vercel JSON parsing and `git diff --check` passed. A narrow-viewport Edge smoke check against the local account handler with mocked Supabase passed registration, email verification, secure cookie handling, profile save/reload, logout and the unavailable guest state.
- `python tools/build_desktop.py` passed in a disposable Windows source copy using the existing desktop virtual environment. The 12.8 MiB verification build matched its SHA-256 manifest and contained the account page assets. Server dependencies, environment files and Supabase configuration were absent from the executable archive.

### Pending owner setup

See [ACCOUNT_SETUP.md](ACCOUNT_SETUP.md) for the service comparison, checklist and exact environment settings. On December 8, 2026, a Supabase project named HALO was created in the confirmed organization on the Free plan, region `ap-south-1`. The profile migration was applied and verified in migration history as `20261208152525`; the `halo_profiles` table has RLS enabled and the Supabase security advisor returned no lints. The Vercel HALO project now has `HALO_AUTH_ORIGINS`, `SUPABASE_URL`, and `SUPABASE_PUBLISHABLE_KEY` set for Production only. Values were checked without decrypting the sensitive key.

Custom SMTP, email templates, and the Auth email/redirect/security settings remain pending because Supabase's SMTP requires a mail-provider credential and the available connector cannot manage those Auth settings. Enter mail-provider credentials only through the approved Supabase setup. `SUPABASE_SECRET_KEY` is also not yet configured, so account deletion and the provider vault remain unavailable until the server-only key is added to Vercel. The account and 14A vault code are now deployed at the production domain; live email and hosted account tests remain pending. The local Docker daemon was inactive. Nothing was released, committed or pushed.

## Task 14A — Encrypted provider-key vault

### Verified starting point

- Task 01A had moved browser keys into session storage, but they still persisted beyond the active tab. Windows did not have a protected credential-store adapter. Task 14 accounts existed, but the API deliberately reported provider sync as disabled. The relay accepted temporary browser keys only.
- Supabase project `HALO` was healthy and had only the existing `halo_profiles` table before this task. Vercel Production had the account origin, project URL and publishable key. It did not have a Supabase server secret or vault encryption key.

### Changes

- Browser provider keys now live in a memory-only store. Startup removes legacy local/session storage copies and gives the user a dismissible choice to keep them for the tab, forget them, or save them to Windows Credential Manager. New desktop keys use the current Windows user's Credential Manager. When Windows storage is unavailable, HALO reports that it did not persist the key.
- The new `halo_provider_connections` table stores AES-256-GCM ciphertext, a per-record nonce/authentication tag, version and masked suffix. AAD binds ciphertext to the verified Auth user ID and provider. RLS is enabled; direct grants are revoked from `anon` and `authenticated`; only the server role has table access. The Vercel vault function verifies confirmed Auth identities and returns masked metadata only.
- Signed-in hosted users can explicitly opt in to save, use for the current tab, replace or remove their own account connection. Relay requests resolve that encrypted connection only after verifying the same account's cookie, then send it to the allowlisted upstream provider. No key enters the response. Existing temporary BYOK remains supported. The Windows executable cannot yet use a cloud-saved connection from another device; it uses local Credential Manager or temporary tab memory.
- The key-save labels now say “HALO account” without implying that the Windows executable can pull that vault. Desktop and hosted account connections remain separate until a secure device authorization flow is added.
- The additive vault migration was applied to the healthy Supabase project. A fresh server-only 32-byte keyring and active version were added to Vercel Production. `SUPABASE_SECRET_KEY` and custom SMTP are still missing, so the vault is unavailable and hosted email sign-up cannot yet be verified. No real provider key was added or used.

### Verification

- `node --test tests/*.test.cjs` passed 74 tests. `python -m unittest discover -s tests -p 'test_*.py'` passed 50 tests; output includes the existing expected mocked disk-full log.
- PGlite covers vault table grants, RLS and account deletion cascade. Mocked vault tests cover encryption, user isolation, replace/delete, key rotation, tampering and relay forwarding. No live inference was used.
- `node --check` passed for the account, vault, relay, and admin modules plus their browser scripts and bootstrap CLI. Python compilation, Vercel JSON parsing, and `git diff --check` passed. The Vercel production deployment reached READY; `/`, `/workbench`, and `/api/relay` returned 200 on `halo-ai-gateway.vercel.app`. `/api/vault` returned the expected fail-closed 503 because `SUPABASE_SECRET_KEY` is still absent.
- The vault is deployed but unavailable until the server-only Supabase key is configured. Custom SMTP and live account/vault checks remain pending. Native WebView testing and desktop-to-cloud vault authorization are not implemented.

## Task 14B — Owner admin and safe testing dashboard

### Changes

- Added service-only role and audit tables with no grants to public, anonymous or authenticated roles. First-owner bootstrap is a one-time database routine bound to an existing verified Auth UID; explicit owner revocation is serialized and rejects removal of the last owner. The bootstrap CLI asks for the existing account email and explicit confirmation; it never creates users or passwords and is not a public API route.
- Added a protected admin API, page and navigation. Every API request verifies the Auth session and role table independently of UI state. The page shows aggregate account count, server provider configuration presence, sanitized audit rows and metadata availability. It exposes no emails, passwords, tokens, prompts, raw provider keys or per-user connection data. Mock scenarios never contact providers or run inference.
- The model list is public metadata and subscription data has no HALO-owned store, so both are reported as not editable rather than duplicated. MFA is documented as recommended. Live owner bootstrap requires a verified owner account, SMTP and the server-only key.

### Verification

- `node --test tests/*.test.cjs` passed all 74 tests after both features were implemented; `python -m unittest discover -s tests -p 'test_*.py'` passed all 50 tests. Syntax checks, Python compilation, Vercel JSON parsing, and `git diff --check` passed.
- The admin migration remains local and the admin page/API are not part of the published 14A deployment. No owner account was created or promoted, and no live model request ran. Admin release requires its reviewed migration to be applied and an owner account to be configured.
- The 14A production deployment is live; 14B has not been deployed. No Git commit or push was made.

### Current-turn update

- Reviewed the isolated TV dark-theme branch and confirmed its edits are limited to the home console casing, trim, bezel, LEDs and their theme transitions. The CRT display itself keeps its existing olive palette for legibility.
- Clarified provider-key storage wording in the 14A branch so the hosted account vault is not presented as Windows desktop sync.
- No tests or build checks were run in this turn. Existing verification results above are historical results from the earlier 14A/14B work, not a fresh run after these wording/theme changes.
# HALO model picker cleanup — 2026-12-09

- Confirmed the workbench still included HALO Local/Cloud simulator registry entries and a fake-response path in the shared task engine. The default model slots were populated with those entries, and README/setup copy promised simulator runs.
- Removed HALO simulator entries and the simulated execution path. The model picker is now a compact searchable flat list positioned beside the active selector. A selected real model is checked; unavailable providers continue into their connection flow.
- Runs now require an enabled connected provider or discovered Ollama model. If none is available, the Workbench asks the user to connect one instead of producing a mock answer. Updated homepage, setup guide, README and current routing docs to describe HALO as a gateway.
- Updated focused test expectations to remove simulator-specific behavior. Tests and builds were not run in this task.
- Remaining visual verification: open the Workbench at desktop and mobile widths and check picker anchoring, scrolling and provider-link behavior.

## Roadmap batch: planning, catalogue evidence and local controls

- Added local-only preflight for the **first** workflow call: token range, estimated maximum charge, known context fit, policy exclusions and retry bound. This does not send a request or predict later stage inputs.
- Run `python tools/workflow_benchmark.py` (or `--json`) for ten versioned, fully offline synthetic briefs. Fixture timing and token costs are not provider measurements.
- Added sourced, date-stamped reasoning-effort and subscription/API comparison pages. Unknown per-setting quality, latency, context or quota is not a ranking.
- Added browser-local history of up to eight successful OpenRouter public catalogue observations. An absent model is not a confirmed delisting.
- Replaced invented monthly allocations with a manual budget planner using known prices, currency assumptions, cache rates and local/free capacity.
- Added a manual local-fit calculator that separates dedicated VRAM from shared memory and explains the context/headroom assumption. It does not install models.
- Routing preferences enforce local-only privacy and a per-run cloud-attempt cap, including billed retries. The current Workbench takes text only. Version-aware learning is not an active provider feature until adapters supply verified immutable versions; historical unversioned runs no longer influence routing implicitly.
- Saved-run history displays deduplicated aggregate cloud usage without treating it as provider-wide quota. Task templates insert user-editable drafts and never automatically submit.
- Cross-device vault access, community install onboarding, a separate interactive failure/quota simulator and live email delivery require separate verification/work. This batch does not change hosted account access or SMTP.

### Follow-up: versioned local learning and what-if replay

- Opt-in learning can collect comparable Ollama outcomes only when the installed model's exact name and full digest match immediately before and after an attempt. It does not record prompts, use cloud model aliases as versions, or run extra inference. The digest check brackets the call; Ollama does not attest to a digest atomically in its chat response.
- `python tools/routing_what_if.py --requests 100 --cloud-quota 30 --retries 1` evaluates hypothetical quotas, deterministic failure intervals and permitted retries. It is separate from the live Workbench and makes no network calls.
- The [community model decision note](HALO_COMMUNITY_MODELS.md) and [Windows vault authorization design](windows-saved-connection-decision.md) document the Explore items. They do not enable automatic installation, native account authorization, or key export.

### Harness observations from ordinary Workbench runs

- Compatibility can reuse the latest answer-format result for a configured exact model name in this Workbench tab, for 15 minutes. It never starts inference itself. If a response has no matching model name, or the route is an alias, it stays Not tested.
- Only provider, model name, verdict and timestamp are carried to the compatibility screen. No prompt, response, API key, account state or Project file is transferred.
- One exact-name response is evidence of the JSON format only, not tool use, accuracy, underlying model version, or broad reliability.

### Workbench reasoning effort

- Settings exposes Low, Medium, and High for only the two exact GPT-OSS models on Groq’s [Chat Completions API](https://console.groq.com/docs/api-reference). An override excludes incompatible routes rather than silently downgrading it. Strict Zero Cost and Local Only retain their existing restrictions.
- Default sends no browser override and preserves each transport’s previous behavior: the hosted relay sends Low for GPT-OSS; the local relay leaves it unset.
- Web and local adapter tests inspect mocked provider requests; no live Groq API or physical Windows run was used. Non-Groq effort settings are not implemented.

### Manual format check

The Harness page provides a fixed sample prompt to try outside HALO. Paste its raw reply to check the structured format and expected answer separately in the browser. Nothing is submitted or saved, and manual results do not become provider observations or alter routing. This is a one-question check, not evidence of tool use.

## Workbench image readiness and visual refresh

Local Pi checks Ollama model IDs and digests when an image is attached. Only metadata goes into this check. Smart and pinned image runs require local vision and tools, and the adapter validates the selected model again. A chat-ready count does not imply image support. The setup hint suggests an optional download. HALO never downloads weights or switches to a cloud image provider automatically.

The model picker scrolls independently of its footer. Full capability evidence and version identity remain in the accessible description and hover title. The shared theme covers all HTML entry points. Browser fixtures cover missing vision, immediate submission, and picker footer visibility.

## Minimal Home and Workbench

Home opens with a draft composer. Continue transfers up to 4,000 characters through same-tab session storage. Workbench consumes the draft once and waits for Send. The static Pages preview links to hosted Workbench without a cross-origin draft. The optional routing demo runs offline.

Workbench uses one resizable desktop sidebar and the mobile drawer. The shared theme uses neutral surfaces and removes hover zoom from cards. Preserve the original static SVG, animated ring and reload splash. KaTeX loads from the local asset path on the first mathematical reply. Escaped formula text remains readable if loading fails. The Windows loopback queue accommodates concurrent asset requests at startup.

The original halo renderer, reload animation and Account artwork were restored after 69ffa4f. The hero ring docks over the navigation wordmark when the demo scrolls. Scrolling farther moves it onto the desktop download section. Reduced motion uses the static SVG. Browser checks cover changing animation frames, docking, static fallback, keyboard focus, draft transfer, theme, mobile tools placement, Incognito and direct or Smart model selection. The Desktop Update controls were exercised with fixture responses only.

Offline verification covered draft handoff and no automatic submission, demo policies, light/dark appearance, sidebar interactions, responsive layouts, pins, and rich replies. Browser fixtures used synthetic responses and the desktop-shaped loopback server. They do not verify a physical WebView2 install or a live provider.


## Restored homepage and Windows interaction checks

Home keeps the draft box and restores model examples, setup and privacy guidance, the Windows section, FAQ and an interactive offline demo. The original ring moves between the opening, sticky wordmark and desktop section. Section reveals and hover animations respect reduced motion. Keyboard users can follow the same links, open FAQ entries and try both demo policies.

The published, checksum-verified Windows v0.3.119 executable ran in its own WebView2 profile and history directory. The test exercised theme and update controls, draft transfer, chat sidebar, Settings, Usage, estimates, Incognito, profile, favorites, pinning, Smart selection, model filters, all six provider tabs, custom model setup, attaching and removing a synthetic file, and New chat. It also checked the guide, account and auxiliary views for horizontal overflow. No inference, account mutation, key changes, history deletion, model download or update installation was performed. A fresh WebView profile does not isolate Windows Credential Manager.

Workbench dialogs use theme surfaces and model filters retain their dropdown arrows. The picker distinguishes a model that is ready for direct chat from an empty Smart routing pool.

Regression checks live in [home interaction](../tests/browser_halo_handoff.py), [model setup](../tests/browser_add_models_from_home.py), [public layout](../tests/browser_public_release.py) and the Workbench browser fixtures. These run against browser fixtures separately from the packaged Windows checks.
