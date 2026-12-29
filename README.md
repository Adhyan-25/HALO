# HALO

[Open HALO](https://halo-adhyan-25.vercel.app) · [Download HALO for Windows](https://github.com/Adhyan-25/HALO/releases/latest/download/HALO-Setup.exe) · [Setup guide](https://halo-adhyan-25.vercel.app/guide)

HALO is an AI assistant for chat, document analysis and coding. Use a single model for a direct answer, let Smart routing divide and check a task, or put a team of local models to work on a Windows project.

<p align="center">
  <img src="docs/media/demo.gif" width="880" alt="HALO’s routing simulator compares a local-only attempt with an adaptive retry using a connected model.">
</p>

## Halodive for Windows

Ask directly in HALO Desktop chat. **Open Chrome** and **Open Chrome then go to google.com** run locally. A follow-up like **Go to example.org** uses the previous browser. No special command prefix or separate app setup is required.

For a task such as **Open Notepad and write a three-item packing list**, HALO uses Smart routing or the model pinned in the composer. It uses the same connections, privacy filters, Strict Zero Cost setting and budget as chat. Review the proposed steps in HALO and select **Run actions** once. Press Esc to decline, or **Stop actions** to stop remaining steps. If HALO misses a computer request, start it with **On my computer,**.

Use **+ → Halodive → Dictate a prompt** to speak for up to 30 seconds, then choose **Done**. Local Whisper or Windows speech recognition adds text to your draft. Review it and send normally. Esc discards the recording.

Try **Read the total in Calculator and put it in Notepad** with both windows open. HALO can inspect the named source without waiting for a planning call. It shows the target window after each action, checks clear results locally and asks the selected model when a decision needs more context. It can continue, check again once, finish early, stop or propose different steps. Review any changes before they run. Stopping prevents further input but cannot undo an action already sent.

- **Cloud vision.** Select a named vision model from your connected models in HALO Desktop. Check the recipient and target apps before choosing **Allow screenshots & run**. When a visual check is needed, HALO sends the target window screenshot and text to that provider. This can use paid tokens. Close sensitive content first. The preview clears when the task ends. The chat answer can include information from the window.
- **Local and text models.** Local Ollama vision models such as Qwen3-VL can check screenshots on this PC. Text models and OpenRouter Auto Free use Windows OCR text only. Cloud text sharing still requires review. For a clear, uniquely labelled numeric transfer, HALO can read the value and check an exact Notepad insertion locally.
- **Scope.** Keep one intended window open per app. HALO checks the named window during the task, with up to eight actions. Direct launch and browser shortcuts capture locally without asking a model to verify the result. Ambiguous windows, missing text, model errors and budget limits can stop a task.
- **Windows controls.** The bundled [Halodive 0.0.1](https://github.com/Adhyan-25/halodive/releases/tag/desktop-v0.0.1) components run inside HALO. Supported actions include inspecting a window, launching known apps, HTTPS navigation, scrolling, selected shortcuts, typing in Notepad or Word, and invoking a uniquely labelled visible button, link or menu item.

## What HALO can do

| Goal | How HALO helps |
| --- | --- |
| [Choose how a task gets solved](#try-smart-routing) | Pin one model or let Smart select eligible models for individual steps, pass results between them and check the answer. Inspect the steps and retries after a run. |
| [Run models on your own hardware](#run-a-model-in-ram-on-windows) | On Windows, load a GGUF model into RAM, use a compatible GPU or map a larger model from SSD. Assign different models to different agents and watch memory use as they work. |
| [Review and change code](#projects-and-local-agent-teams) | Give local reviewers separate assignments. Inspect their findings, choose what reaches the lead and approve edits or test commands individually. |
| [Work from source material](#documents-and-usage) | Find passages in notes or searchable PDFs with page or line references, without calling a model. Choose a model separately for analysis. |
| [Control cost and privacy](#workbench) | Check estimated costs and context before sending. Strict Zero Cost limits routing to eligible local models and verified free OpenRouter text routes. Choose a local model to keep inference on your computer. |

## Find what you need

- **Web** · [Open Workbench](https://halo-adhyan-25.vercel.app/workbench), connect a cloud provider and ask a question. Open and download file copies, or link a folder in a browser that supports directory selection.
- **Windows** · [Install HALO](#windows-quick-start) for local inference, project folders, agent teams and approved commands. You can also use cloud models.
- **Terminal** · [Run the CLI](docs/HALO_CLI.md) interactively or pipe in a task. It uses the Workbench router with separate settings. CLI runs stay out of Workbench history.
- **Contributors** · [Run HALO from source](#run-or-build-from-source), [verify changes](#verification) and see [what comes next](#what-comes-next).

For a first chat, choose **Learn**, **Write** or **Code** to try a sample prompt. You can also type your own question without attaching files or requesting citations.

## Windows quick start

1. [Download HALO-Setup.exe](https://github.com/Adhyan-25/HALO/releases/latest/download/HALO-Setup.exe). Close older copies of HALO, then run setup on Windows 10 22H2 or Windows 11 x64.
2. Leave **Download and install Ollama** selected if offered. Setup reuses an existing installation. On a new PC it downloads the official Windows installer (about 2 GB) and checks its SHA-256 before running it. Setup also gets Microsoft WebView2 if it is missing.
3. Open **HALO** from Start and go to **Workbench → Add models → Download model**. Choose **Qwen 2.5 3B** for a first chat or **Gemma 3 270M** for the smallest download.
4. Check the size, click **Download model**, then **Use in Workbench**. Try “Give me three ways to remember a new word.”

No terminal, separate Python, Node, Pi setup or API key is required for local chat. The installer includes HALO, Magnitude, llama.cpp, Pi tools and the PDF reader. Ollama installs separately for your Windows account. Allow [at least 4 GB for Ollama](https://docs.ollama.com/windows), extra space for setup and room for the model you choose. Windows may warn about the unsigned HALO installer.

## Web and cloud models

Open [Workbench](https://halo-adhyan-25.vercel.app/workbench) and choose **Add models → Connect a provider**. Connect Gemini, OpenAI, Anthropic, Groq or OpenRouter with your own credentials. The hosted site supports cloud models. Install HALO Desktop for local downloads, hardware detection and private inference.

## Try Smart routing

Ask “Extract the seat count from Room Amber, Seats 24. Then calculate the total cost at $15 per seat.” Smart can assign steps by task type, model preferences, available context and cost. It can run two independent text steps in parallel on different providers. A context, output or quota limit can trigger a handoff to another eligible model. A direct choice stays pinned. See [how assignments work](docs/SMART_ASSIGNMENTS.md).

Use **Local only** to keep all steps on your computer. Cloud steps can receive intermediate answers from earlier models. **Strict Zero Cost** restricts paid routes. Open **Worked for…** to inspect which models ran, elapsed time, token usage and estimated cost.

## Choose a model in Workbench

Open the model menu beside Send and search by model or provider. Connected models are ready to select. Other cloud models show which provider to connect. Strict Zero Cost hides paid and unverified cloud choices.

On Windows, select a detected GGUF or **Browse GGUF files**. Choose **Run on GPU** to load the layers on a compatible graphics card, **Load in RAM** to use the CPU, or **Run from SSD** to load parts as needed with automatic GPU help. The menu compares estimated memory needs with available space and disables GPU or RAM if the model is too large. Capacity can change during loading. Switching unloads the current built-in model. Use **Use loaded model** to keep it.

## Workbench

| Feature | How to use it |
| --- | --- |
| **One model** | Select a specific model in the composer for one direct request. No plan, model assessment, retry, or model fallback is added by HALO. |
| **Smart routing** | Use it to choose among eligible, connected models. HALO can answer directly or plan several steps, check a step's output, and retry or switch models when needed. When your settings and allowances permit, a different model at least as capable (by price) checks the answer; otherwise the same model checks itself, and the run says so. Open the **Worked for…** or **Stopped after…** row after a reply to see what actually happened. If you change the model or switch between a chosen model and Smart routing, HALO marks the change in the conversation when you next send. |
| **Cost and context** | Use **Tools → Check cost and context** before sending. In **Settings → Advanced settings** adjust the routing pool, task breakdown, fallback, token allowance, or estimated spend limit. HALO can pick local context and reply limits automatically; manual overrides are under Advanced settings. **Strict Zero Cost** restricts routing to eligible local models and verified free OpenRouter text routes. Estimates and limits are not provider billing guarantees. OpenRouter prices apply only to its routes. See [how estimates work](docs/WORKBENCH_ESTIMATES.md). |
| **Readable replies** | Replies support Markdown, scrollable tables, code, equations, and matrices. Supported models stream text while generating. Smart labels its draft until review. **Stop generating** keeps the text received so far. **Copy** copies the original response text. |
| **Chats** | Start a **New chat**, or use a saved chat's **⋯** menu to pin, unpin, rename, or delete it. You can browse older chats while a reply runs. Older saved chats open read-only; sending from that view starts a new chat. Edit an earlier prompt in the active chat, then choose **Send edited prompt** to branch without changing the original. |
| **Incognito** | Use **Tools → Incognito** for a chat that HALO keeps out of browser storage and its local database. Leaving incognito or reloading clears it. Cloud models still receive the prompts you send, and provider retention is separate. |
| **Delete all history** | In **Settings → Advanced settings → Saved history**, choose **Delete all history** and confirm. The same action is available from **History**. It deletes saved chats, runs, pins and sidebar project links in this browser profile. Files on disk remain unchanged. On HALO Desktop, it also clears saved runs on this computer, including older runs not shown in the list. Accounts, settings, provider keys, and other browser profiles are unaffected. |

If a pinned plain chat reply stops early, Workbench keeps usable text and labels it incomplete. **Continue reply** is available in the active chat when the model matches. Leave the composer empty. Continuing sends a short excerpt of the request and the end of the reply to that model as a new request. Cloud charges may apply. If no words arrived, **Edit and retry** brings the question back for review. Cancelling the edit restores your draft. Smart handoffs and tool calls cannot resume this way.

To evaluate Smart routing, ask the same question in two fresh chats, once with a pinned model and once with Smart. Open **Worked for… → Compare answers blind** on the second reply. Choose a reply and reveal the routes to compare time, cloud tokens and estimated spend. [Review and export a comparison](docs/ROUTE_REVIEW.md).

### Find and reuse answers

Open **Search** in the sidebar or press **Ctrl+K** (**⌘K** on Mac). Search runs locally across loaded chat titles, messages and tools. Use the arrow keys and Enter to open a result.

Use **Find in chat** to jump to an exchange in the current conversation. Select part of a reply and choose **Quote** to append the passage to your draft. With no selection, HALO quotes the whole reply.

### Reuse text and schedule reminders

For a ready-made starting point, open **Browse templates** in a new chat or find **Task templates** with **Ctrl+K**. Preview a prompt, insert it and replace the highlighted placeholder.

| What you want to do | Where to start | What gets saved |
| --- | --- | --- |
| Keep a preference or answer excerpt | Select text and choose **Remember**, or open **+ → Saved memories** and choose **New memory**. | One editable note of up to 2,000 characters. Use **Forget** to remove it. |
| Reuse instructions across models | Open **+ → My skills**. Write instructions or import a downloaded `SKILL.md`. Review it, choose **Save skill**, then turn on **Use with all chat models**. | A name, optional description, up to 16,000 characters of instructions, and your choice to enable them. |
| Return to a prompt later | Open **+ → Scheduled prompts**. Type a prompt or choose **Use current draft**. Pick a local time and choose once, daily or weekly. | Up to 4,000 characters of prompt text and the schedule. Files, permissions and model settings stay out of reminders. |

**Shared skills.** Enable a skill once in this profile. Switch models or change API keys and it stays on. The button above the draft shows which skills are active. Select it to change them. Every model participating in a text chat receives their names and instructions, including cloud providers, Smart retries, reviewers and comparisons. Incognito, attachments, team tasks and tool requests skip shared skills. Editing a skill turns it off until you enable the new version.

You can enable several skills together, up to 24,000 characters in total. **+ → Check cost and context** includes the enabled instructions. Long skills can exceed a model’s context or your cloud allowance.

**Add to draft** appends text for review on a single request. Use this for skills with fillable fields such as `{{audience}}`. The filled values stay out of the saved skill and its Markdown export. HALO never automatically inserts a memory or sends a scheduled prompt.

**Reminder timing.** Open the due count above the composer. **Done** removes a one-time reminder or moves a recurring reminder to its next future occurrence. **Delete** cancels the series. Missed occurrences appear once when you return to Workbench. There are no system notifications.

**Storage and privacy.** Each browser or desktop profile holds up to 50 items of each type in plain text. Anyone sharing the profile can read them. Avoid secrets. Incognito hides these tools. Clearing chat history leaves these items intact. Deleting an item leaves copies already sent in chats.

**Moving skills.** The website and Windows app have separate profiles. Export a skill as Markdown and import it in the other profile. HALO accepts UTF-8 Markdown files up to 64 KiB and reads the body, name and description. It never executes bundled scripts or loads linked files. Imported skills start off.

## Documents and usage

- **Ask about notes:** Choose **+ → Attach files** and select up to six text, Markdown, or searchable PDF files. **Source mode** quotes matching passages with file, page, or line references. It does not call a model, use your chat history, or upload your notes. Scanned PDFs need text recognition first. See [file limits and tips](docs/HALO_SOURCE_ATTACHMENTS.md).
- **Document analysis** is available for a single text or Markdown file. Pick the model yourself and confirm before sending to the cloud. There is no fallback or saved analysis.
- **Ask about an image:** Paste or attach one PNG, JPEG, or WebP up to 2 MB. A removable preview appears above the message box. Select a connected Gemini 2.5 Flash or Flash-Lite model and confirm before sending the image and question to Google. HALO won’t silently switch models, send earlier messages, or save the image or answer to chat history.
- **Usage** shows recent cloud attempts (including retries) and reported tokens from saved runs, not your provider's bill or balance. **History** offers date ranges and a daily CSV with totals, not prompts or keys. The OpenRouter allowance check reports limits exposed for the connected session or device key; it sends no prompt and does not infer account credits or query a web-vault key. Incognito chats and document analysis are excluded from these saved-run reports.

## Local models, accounts, and updates

- **Local setup** is covered in the [Windows quick start](#windows-quick-start). For offline chat, use a downloaded model and select **Local only**.
- **Community models in Desktop chat:** Two reviewed Dolphin and Huihui installs display a friendly publisher name and a **Community · Ollama** badge when the exact installed tag and full manifest match. Other installs keep their regular tag. Picking one does not change routing, model permissions, or Incognito.
- **Community inventory:** **Settings → Community models on desktop → Load inventory** reads installed Ollama tags. You can record publisher labels, including an uncensored label, for the exact installed model. HALO does not verify those labels or enable, download, or change routing from this inventory. It is separate from the guided starter-model download. See [what the inventory does](docs/HALO_COMMUNITY_MODELS.md).
- **Provider connections:** A session key stays in the current tab. Windows can optionally remember a device key in Windows Credential Manager. Where the hosted account vault is configured, you can explicitly save an encrypted connection to your HALO account. Connected API keys are kept out of saved run traces. Desktop opens sign-in in the system browser and cannot use web-vault keys in native Workbench. Copying a saved vault key is not part of this release. See [account setup and verification](docs/ACCOUNT_SETUP.md).
- **Update the EXE:** In HALO Desktop, **Update** opens the updater on the current page. Check your installed version or choose **Check for updates**, then **Update & restart** if you want to install an available update. A website deployment does not update the EXE. The [Windows release page](https://github.com/Adhyan-25/HALO/releases/latest) lists published builds.

## Edit a document on Windows

Choose a supported local Ollama model, attach one text or Markdown file (up to 2 KB), and choose **Edit document**. HALO shows the proposed text and lets you download an edited copy. It does not overwrite the original or save the edit to chat history. Compatible models can use Pi's bounded document tools; Qwen3 4B uses a separate guided local edit. The hosted Workbench and cloud models do not offer this editing mode.

## Projects and local agent teams

Use **Projects → +** in the Workbench sidebar to group conversations. Choose **+** beside a project to start a chat, or use **⋯ → Move to project** on a saved chat. The project’s **⋯** menu lets you link folders, open the editor, create a file and edit the project name or GitHub link. [Project storage, permissions and browser support](docs/HALO_PROJECTS.md#sidebar-projects)

In [GitHub sync](docs/HALO_PROJECTS.md#github-sync), sign in to pick a repository, work on a branch and review each push and draft pull request. Windows also supports isolated Git worktrees.

Suppose a change to a date parser broke a test. In Windows Workbench, choose a local model, attach a trusted **Project folder** and choose a read-only review or **Parallel review, then build**.

> Review the failing date test. Have one reviewer trace how the parser handles empty input and another check the expected behavior in the tests. Compare their findings and propose the smallest fix.

1. **Investigate.** In **Set up subagents**, assign one reviewer to the parser and one to the tests. Reviewers can list folders, read files and search a named file with your approval. They cannot edit files or run commands.
2. **Choose the next step.** Enable **Review findings before the lead answers** to inspect excerpts and add direction. In a build workflow, choose **Plan only** or **Build with approvals**.
3. **Verify the result.** In a build, review the proposed edit and test command separately. Inspect the diff in **Changes** and the command output in **Project activity**. Denying a later action stops the request. Earlier approved changes remain on disk.

You can also [use the editor without a model](#project-editor) or [ask a team a question without sharing a folder](#coding-with-a-local-team). See [project permissions and limits](docs/HALO_PROJECTS.md#windows-workbench).

### Work on a project in Windows

1. In Workbench, choose one installed local model, then **+ → Project folder**. Select a folder you trust. This enables project tools for that folder.
2. For a single agent, describe the task directly. For a team, select the workflow and assignments before sending. Folder access expires after 30 minutes.
3. Check the folder, model and action in each Windows prompt. **Allow once** grants just that action. **Deny** stops the request. Review the diff before allowing an edit.
4. Open **Project activity** to see what finished. Expand a command to see the exit code and output. Choose **Disconnect** to finish.

Commands start in the selected folder. Tests and builds run project code with your Windows permissions, which can access other folders and the network. Project answers and activity stay out of saved chat history. See [project limits and supported commands](docs/HALO_PROJECTS.md).

### Project editor

In Workbench choose **+ → Project editor**. On Windows choose a project folder, or use **Open editor** on an attached project. Browse files, edit in tabs, find text with **Ctrl+F** or search open tabs with **Ctrl+Shift+F**, inspect **Changes**, then press **Ctrl+S** and review the save. **Save copy** makes a separate draft. The **Terminal** runs supported commands with Windows approval. **Preview** shows static HTML, Markdown or a running local site. These actions do not require a model.

On the website, use **Open files** for local text copies or **+** in the explorer for a new draft. Use **Download** to keep each edited file before returning to chat. The browser editor cannot run desktop commands. [Editor controls and limits](docs/HALO_PROJECTS.md#project-editor)

### Coding with a local team

On Windows, choose a local model, then **+ → Set up subagents**. Start with the default pair or choose one to six agents, assign tasks and models, and set **Run at once**. Choose **Done** and send a shared question in chat. Follow each agent in Workbench and read the lead's answer. Each request uses only the current message and assignments. Choose **Use solo chat** to stop using the team.

For code review, choose **Add project folder (optional)**. Choose **Parallel review, then build** if the lead should request edits or developer commands. Windows asks for approval before each project action. [Project controls and approvals](docs/HALO_PROJECTS.md)

#### Different GGUF files without Ollama

1. Load a lead GGUF from the model menu. HALO returns to chat when it is ready. Choose **Done** if it is already loaded. In **Set up subagents**, set **Run at once** to at least two.
2. Choose **Same as lead** for one agent. For another, choose a different GGUF from the model menu or add it with **Browse GGUF files**. Leave **Auto** selected or choose **Load in RAM** or **Run from SSD** for each additional file.
3. Enter the agents' tasks and send the shared goal. The lead stays loaded. Extra models share available GPU memory by default. Clear **Use GPU when available for extra models** to keep them on CPU. Extra processes close after their last active agent finishes. Distinct files can run together even if the lead has one slot. SSD still needs working memory.

During a team run, **This computer** shows live RAM, GPU memory and drive usage. Check each agent for its model's memory use. When another model finishes, Auto can use the freed space before the next reply. A model may briefly reload while the team keeps its progress. Open **How memory is shared** for details.

### Follow a local team

The progress bar counts completed reviewers and the lead. Open **Activity** to see the latest 150 status changes, most recent first. Filter by agent to trace waits, tool approvals and model placement. Times are relative to the start of this run. The activity list stays in the current view.

### Pause before the lead answers

In a Windows team, turn on **Review findings before the lead answers**. Uncheck excerpts to omit them from the lead’s prompt. The activity view still shows the findings. Add up to 500 characters of direction and continue or stop. A review-only project stays read-only. In a build workflow, choose **Plan only** to keep this run read-only or **Build with approvals** to allow the lead to request changes. Windows still asks before each project action. The local run stays occupied for up to three minutes and stops if you do nothing. Reviewers do not run again. Closing the app loses the pause.

### Resume a project review on Windows

1. Select a project and pause the team before the lead runs. Check the excerpts you want to keep. Review the goal, paths, version fingerprints and optional direction. Confirm they are safe to save, choose **Save project checkpoint**, then **Stop here**.
2. After restart, select the original folder and local lead. Choose **Parallel review only → Set up subagents → Open project checkpoint**. Read the findings, revise the direction or discard the file from the preview.
3. With an empty draft, choose **Check versions and run read-only**. Approve a fresh local check. A missing or changed file or changed listing blocks the run. Start a new review if that happens.

Only the lead’s plan and test checklist resume. The file contains plain text, relative paths and fingerprints of reviewed files or listings. It carries no folder grant, tool approval or command queue. Keep it private. HALO blocks common credential patterns, but you must check the excerpts for sensitive content. Incognito and reviews without versioned inputs cannot export a project checkpoint. After an interrupted edit or command, inspect its effects before approving any repeat.

### Resume a chat team after restart

While paused in a regular Windows chat team without a project, choose **Download checkpoint** and then **Stop here**. The JSON file contains your goal, checked excerpts and direction in plain text. Keep it private. HALO excludes the live decision token, model settings and folder access. Download is unavailable in Incognito.

Later, select a local lead, choose **Set up subagents → Open chat checkpoint**, and inspect the goal and excerpts. Edit the direction if needed. With an empty draft, choose **Run lead only**. This starts a new synthesis using the selected model and normal chat history settings. It does not rerun reviewers or restore an unfinished generation.

### Reuse assignments

On Windows, open **Set up subagents → Assignment templates**. Preview a preset or import a JSON array of one to six task strings. **Replace assignments** updates the team size and tasks. Check the models and concurrency before sending. **Export current tasks** downloads plain text as JSON, including any sensitive details you typed. It excludes chat, credentials stored by HALO, model settings and folder access.

## Developer diagnostics and Projects

- **Compatibility checks:** Use **Add models → Developer diagnostics → Check harness compatibility** after configuring models. This shows available provider-declared structured-output support and any verified evidence from that Workbench session. The offline controller example uses a sample with bounded mock search and read tools. This is not a live multi-model agent: the checks do not grant shell, Git, write, or file-upload access to a model.
- **Optional comparisons:** [Compare models and usage](https://halo-adhyan-25.vercel.app/workbench#compare) in Workbench (live requests can incur charges). The compatibility page also offers an offline simulator and synthetic workflow replay; neither measures live quality, usage, or prices. The [reasoning effort explorer](web/effort.html) and [plans and API costs comparison](web/plan-comparison.html) show documented settings and a dated pricing snapshot.
- **Projects:** The [read-only Projects preview](docs/HALO_PROJECTS.md) can show approved text files and local Git branch/commit metadata on supported POSIX systems started with `--project-root`. It does not run Git, write files, or upload your folder. The hosted app has no access to a local project folder. On Windows, use [Project folder](#work-on-a-project-in-windows) for approved actions. The GGUF folder picker only locates model files.

## CLI and Pi tools

For the terminal, install the [npm CLI](https://www.npmjs.com/package/halo-workbench) with Node, or download the [Windows CLI ZIP with Node and Pi](https://github.com/Adhyan-25/HALO/releases/latest/download/HALO-CLI-Windows-x64.zip) and use `.\halo.cmd` from the extracted folder.

```sh
npm install -g halo-workbench
halo help
halo models
halo run "Draft a weekly study plan"
halo run --smart "Compare two approaches and check your conclusion"
halo run --model ollama:qwen2.5:3b "Write a short welcome message"
```

Choose Smart or a model interactively. In a Smart run, use `/model` to list choices, `/model PROVIDER:MODEL` to pin upcoming stages and `/model smart` to resume routing. Only explicit project sources require excerpts. The [CLI guide](docs/HALO_CLI.md) covers limits, local models, cloud approvals and per-step preferences.

On Windows, pick a local model and choose **Tools** beside the prompt for one request. Try “Run node --version and tell me the result” or “Use the calculator to multiply 18 by 24”. The button adds `/agent`. The chat shows how many tools ran and lists completed commands. A model may answer without calling a tool. RAM and SSD models follow text instructions to request tools, so results depend on the model. Smart tool routing uses eligible local Ollama models with native tools.

For text, Markdown or searchable PDFs, select **Local Pi agent** under Document mode. Pi can read and search the selected text and run commands on it. Images need a local Ollama model with vision and native tools. Attachment answers are unsaved. The hosted Workbench links to Windows under **+ → Local models & tools**.

In the [Windows CLI ZIP](https://github.com/Adhyan-25/HALO/releases/latest), try `.\halo.cmd run --agent --smart "Calculate 18 times 24"`. The CLI agent uses Ollama and accepts `--image chart.png` and `--document notes.md`. See the [command list, limits and examples](docs/HALO_CLI.md#local-pi-agent).

The npm release is versioned separately.

## Windows model setup and hardware

### Download a model inside HALO

The picker starts a stopped default Ollama installation on demand. Select a model in the picker or click **Download** on its catalogue card. HALO shows the estimated download and checks disk space before transferring weights. Use **Cancel download** to stop or retry. Already installed models can be used immediately. Downloads never start just because you opened the picker.

| Ollama model | Approximate download |
| --- | ---: |
| Gemma 3 270M | 292 MB |
| Qwen 2.5 1.5B | 990 MB |
| Llama 3.2 1B | 1.3 GB |
| Qwen 2.5 3B | 1.9 GB |
| Qwen 3 4B | 2.5 GB |
| Qwen 2.5 7B | 4.7 GB |
| DeepSeek R1 7B | 4.7 GB |
| Qwen 2.5 14B | 9 GB |

Unsure which size to try? Choose **Local model fit → Scan this PC** for a Qwen suggestion, or enter memory manually. HALO prefers a suitable installed model and checks free disk space before suggesting a download. The estimate includes context memory and reserves 1 GB of disk space beyond the download. Other apps can still affect loading. After a failed direct Ollama chat, **Check smaller model** opens setup and keeps your draft. You decide whether to download and retry. Model availability, sizes and license terms depend on the [Ollama library](https://ollama.com/library). A chat model may lack tools, image input or support for a particular routing step.

If you skipped Ollama, rerun HALO-Setup.exe and select it, or [use Magnitude](#run-a-model-in-ram-on-windows). If you installed Ollama in a custom folder, open it from Start and select **Check again**. For an external download, refresh **Settings → Routing pool → Refresh local models**.

### GGUF downloads

Every PC sees the same list. HALO checks free disk space for the remaining files plus 1 GiB of headroom. RAM and VRAM do not filter the list. Choose **Model & license** to check terms before downloading. Each download is a pinned Q4_K_M release from Hugging Face.

| Model | Download |
| --- | ---: |
| SmolLM2 135M | 105 MB |
| Qwen3 4B / 8B / 14B | 2.50 / 5.03 / 9.00 GB |
| Qwen3 30B-A3B / 32B | 18.56 / 19.76 GB |
| Qwen2.5 72B | 44.01 GB |
| GPT-OSS 120B | 62.77 GB |
| Qwen3 235B-A22B | 142.15 GB |
| DeepSeek R1 671B | 404.43 GB |
| Qwen2.5 Coder 7B / 14B / 32B | 4.68 / 8.99 / 19.85 GB |
| Qwen3 Coder 30B-A3B / Next 80B / 480B-A35B | 18.56 / 48.53 / 290.06 GB |
| Kimi K2 1T | 620.78 GB |

Use **Choose folder** to save to another local drive. The default folder is %LOCALAPPDATA%\Relay\LocalEngine\GGUF. HALO streams one file at a time and verifies each SHA-256 before making it available. **Pause download** keeps partial files. To resume after restarting, choose the same parent folder and model again. Use **Browse files** to load other compatible GGUF models.

### Run a model in RAM on Windows

In Workbench, choose **RAM / SSD → Run in RAM**. Pick a model from the list to use it for the current draft. To load a GGUF from disk, choose **RAM / SSD → Run from SSD** and select the file. HALO selects it for chat when loading finishes. If an engine is already running, the same menu lets you switch engines. **Manage models** opens downloads, CPU options and folder settings.

1. Use the installed Windows app. You can skip Ollama when using this path.
2. Open **Add models → Run in RAM → Start engine**. HALO checks the default Ollama, Magnitude and Hugging Face folders. Use **Choose GGUF folder** for other trusted local files. The engine scans that folder for the current session.
3. Choose a compatible model and select **Use in chat**. For Smart, enable the model in **Settings → Routing pool** and select **Local only** to exclude cloud providers. Stop the engine to release memory.

The installer includes the [Magnitude inference engine](https://github.com/magnitudedev/magnitude) and planner. It needs no separate Magnitude app, Python, Node, Ollama or API key. HALO automatically uses a compatible GPU through Vulkan when available. Stop the engine and choose **Start with CPU only** for a system RAM run. The first GPU reply can take several minutes while kernels compile. In **Run in RAM**, check the selected device and estimated RAM and VRAM. After a reply, choose **Refresh** to see the engine’s allocations for the loaded model. Those numbers include model context and compute buffers and exclude the rest of the app and driver. Only installed models with a resident plan and enough free RAM are offered. A large model can still exceed your PC’s capacity.

Model weights are separate. Reuse your own compatible files or choose the optional **Download LFM3 1.7B** button when no eligible model is available. That downloads 1.85 GB from Hugging Face under the [LFM Open License](https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/blob/cd0c74c575b5c416f3011b5b4c298077f26ca8c2/LICENSE). The engine is local and text-only. Hosted HALO cannot start it.

The [portable EXE](https://github.com/Adhyan-25/HALO/releases/latest/download/HALO.exe), source server and [standalone CLI](docs/HALO_CLI.md#magnitude) can still use a separately running Magnitude service. Run `magnitude serve` and refresh local models. Desktop uses that service only when the built-in engine is off.

### Run a large model from SSD on Windows

1. Install the latest [HALO-Setup.exe](https://github.com/Adhyan-25/HALO/releases/latest/download/HALO-Setup.exe). The EXE-only updater cannot add the engine. You can skip Ollama for this path.
2. Open **RAM / SSD → Download a model** or **Add models**. If the RAM engine is running, select **Stop engine** first.
3. Open **Download a model**, pick a size and select **Download**. If you already have the weights, skip the download and choose a detected GGUF or use **Browse files**. For split weights, keep all parts in one folder and open the first file, such as model-00001-of-00002.gguf. No merge or second copy is needed.
4. For a downloaded or detected model, select **Run from SSD** or **Load in RAM**. For concurrent model requests, enable **Advanced loading options → Parallel slots** before loading. Choose **Use in chat** once the model is ready. Start with a short prompt. **Stop engine** releases the model. If GPU loading fails, try **CPU only** before loading again.

#### Running beyond RAM

HALO sets no time limit on SSD loading or generation. Use **Stop engine** during loading or the square stop button during a reply to unload the model. The operating system, drivers and available memory can still interrupt a run.

HALO ships [llama.cpp b13171](https://github.com/ggml-org/llama.cpp/releases/tag/b13171). It maps weights from disk, lets Windows cache pages in RAM, keeps expert weights on the CPU side and fits other layers to a compatible Vulkan GPU when possible. The displayed GB figure is the size of the files. Actual RAM and VRAM usage varies. An SSD helps when the active weights exceed RAM. Loading and even a short answer can take minutes.

This mode supports text generation on compatible GGUF architectures and quantizations. Each GGUF process uses a 2,048-token context by default and up to 512 new tokens per request. With two to six parallel slots, each gets 4,096 tokens. You still need every weight file and enough working memory for buffers. Raw Safetensors, projector files and arbitrary checkpoints cannot be opened here. HALO never downloads a replacement when a file fails to load. A 23.14 GB two-part Qwen4 35B A3B GGUF answered short local prompts on a 14 GiB RAM laptop with a 4 GB GTX 1650. Kimi K3 has not been tested.

## What comes next

The [roadmap](docs/HALO_FEATURE_ROADMAP.md) tracks what shipped and what still needs testing. The next priorities are to observe first-time users, measure model fit on different Windows PCs and compare Smart with Direct on live tasks. Project recovery currently resumes read-only reviews. Inspect any interrupted edit or command before deciding whether to repeat it.

## Run or build from source

See [verification steps](#verification) and the [implementation handoff](docs/IMPLEMENTATION_PROGRESS.md#current-handoff).

The local service requires Python 3.10 or newer. To test searchable PDFs, use Node 22 and stage the pinned PDF worker:

```sh
git clone https://github.com/Adhyan-25/HALO.git
cd HALO
npm ci --ignore-scripts
npm run stage:pdf
python app.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) if the browser does not open. For details on hosted authentication and mail setup, see [Account setup](docs/ACCOUNT_SETUP.md).

To build the portable EXE on Windows x64:

```powershell
python -m venv .desktop-venv
.\.desktop-venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
.\.desktop-venv\Scripts\python.exe tools/build_desktop.py
```

The build writes `dist/HALO.exe`, SHA-256 checksums, and third-party notices. Local run history is stored in SQLite at `~/.relay-workbench/runs.sqlite3` unless `RELAY_DATA_DIR` is set. The WebView profile and preferences are kept separately from the executable.

### Windows installer and upgrades

After the desktop build, run `./tools/build_installer.ps1` in the activated environment with Inno Setup 6 installed. The Windows workflow builds HALO-Setup.exe, validates the installed engines and removes the test install before publishing. The release includes checksums and third-party notices. The installer is unsigned.

Setup installs for the current Windows user under %LOCALAPPDATA%\Programs\HALO. The existing updater replaces HALO.exe only. Run the latest installer to add, repair or upgrade the bundled engines. Close HALO before switching versions. To roll back, run a prior compatible installer from the releases page. Uninstall through Windows Settings. Uninstalling HALO leaves Ollama and its downloaded models in place. The WebView profile, Credential Manager entries, history and model files remain separate, including optional downloads under %LOCALAPPDATA%\Relay\LocalEngine\models. Portable copies remain in place.

## Verification

With Python Playwright and Chromium installed, run these credential-free checks from the repository root:

```sh
python tests/browser_public_release.py
python tests/browser_local_model_setup.py
python tests/browser_local_model_fit.py
python tests/browser_workbench_model_mode.py
python tests/browser_chat_projects.py
python tests/browser_github_sync.py
python -m unittest discover -s tests -p test_project_sync.py
python tests/browser_project_editor.py
python tests/browser_workbench_chat.py
python tests/browser_workbench_chat_privacy.py
python tests/browser_workbench_clear_history.py
python tests/browser_workbench_documents.py
npm run stage:pdf
PYTHONPATH=. python tests/browser_workbench_pdf_source.py
python tests/browser_workbench_reply_reveal.py
python tests/browser_workbench_metrics.py
```

The fixtures exercise the local pages, routing and provider responses with synthetic inputs, and history behavior against temporary data. They do not prove a live cloud key, email delivery, a particular Vercel deployment, provider charges, or a particular Windows/WebView2 release build. Check those separately before calling a release verified.
