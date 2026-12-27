# Local projects

## Sidebar projects

Open **Projects** below Search and choose **+** to create a project. A GitHub repository is optional. Pick a repository or enter `owner/repository` for a shortcut that opens GitHub. Choose **GitHub sync** separately when you want to work with repository files.

- **Chats**. Choose **+** beside a folder to start a chat inside it. Move a saved conversation from its **⋯** menu. Pin a chat to bring it to the top of its folder. Click the folder name to collapse or expand the list. **Show more** reveals older chats.
- **Files**. Hover over a folder or focus its controls and open **⋯**. Choose **Link folder** and select a directory. Link additional directories the same way. Open a listed folder to browse its files. Use **New file** or the editor’s **+** to create a draft and **Save** to write it.
- **Windows**. The picker saves the selected path in this profile. One folder connects to the current chat at a time. Reopening a disconnected folder requires selecting the same path again. The editor and local project tools use Windows approvals.
- **Web**. In browsers with directory selection, only the folder name is saved. Select the directory again each time and check the location, especially when folders share a name. Choose the matching filename and directory in the save picker. Browsers without folder access can still open individual text files and download drafts. Terminal commands require Windows.
- **Privacy**. Project names, links and chat associations stay in plain text in this profile. Grouping conversations gives a model no additional context. Incognito hides the project controls. **Edit project → Remove** returns chats to the main list. **Delete all history** also clears sidebar projects. Neither action deletes files on disk.

## GitHub sync

Choose **Projects → +** or edit a project. Select **Sign in with GitHub**, finish in GitHub and choose a repository from **My repositories**. You can also enter a repository URL. Save the project and choose **⋯ → GitHub sync**.

- **Windows** uses [GitHub CLI](https://cli.github.com/) for sign-in, the repository picker and draft pull requests. If you already signed in through the CLI, choose **My repositories** directly. Git itself still needs credentials for private clones and pushes.
- **Hosted Workbench** shows a one-time code. Open GitHub from the panel, enter the code and review the permissions. Public access is the default. Including private repositories requests full GitHub repo scope. Signed-in operations pass through the HALO server. The encrypted browser session expires after an hour. **Disconnect GitHub** clears this browser session. Revoke the app in GitHub settings to withdraw authorization.

### Branches and draft pull requests

After connecting a checkout or pulling a repository, expand **Branches and worktrees**. On Windows, switch between local branches or create a new one from the displayed commit. For a separate working directory, enter a new branch name and choose **New isolated worktree**. Select an empty folder outside the checkout and review both paths. HALO connects to the new folder. Uncommitted edits stay in the original folder. Both folders share repository history.

The web picker lists up to 100 remote branches. **Create branch** asks before creating a remote branch from the displayed commit. Publish pending edits before switching. A browser branch has no local Git worktree.

After pushing, expand **Open draft pull request**. Set the destination branch, title and description. Review both commit IDs, the destination and the file patches. Windows may ask you to fetch the target branch in Git first. The browser stops if GitHub cannot supply a complete text comparison. HALO rechecks both branch tips immediately before requesting the draft. If either changed, refresh and approve the new comparison. GitHub creates drafts against branch names, so a branch can still move during or after creation. Check the linked draft before merging.

Windows shows up to five recent test, lint and build command outcomes from this folder session. **Skipped** means the command did not start. **Failed** includes a nonzero exit code. **Interrupted** means HALO could not confirm completion. Results may predate your edits. Rerun relevant checks before approval. A browser workspace does not execute project tests. **Back to editing** preserves its draft. Commit preparation, push and draft creation each require their own decision.

### Windows checkout

1. Install Git for Windows, configure a commit name and email, and sign in to GitHub through Git. HALO uses the installed Git credentials. Work only in trusted checkouts because Git can run configured hooks and filters.
2. Choose **Clone into empty folder** to download the default branch, or **Choose checkout** to pick an existing repository root. **Use connected folder** reuses a linked checkout while its permission lasts. Both fetch and push URLs for `origin` must match the project on github.com.
3. **Pull** downloads the current branch and advances a clean checkout only when it can fast-forward. Resolve conflicts, divergence or local changes in Git first.
4. **Open editor** to create or edit files. To ask local agents for changes, close sync and use the connected folder in Workbench. Review and approve each edit. Reopen sync and **Refresh changes**.
5. Select new or modified text files, write a one-line message and choose **Review commit**. Windows shows the proposed diff. **Allow once** commits locally. Existing staged work blocks this action. If Git fails after staging, inspect the index before retrying.
6. Choose **Review push** separately. Check the repository, branch, commit and diff in the Windows prompt. Approving sends one commit to the matching branch. HALO refuses a mismatched remote or a branch whose tip is not the parent of the reviewed commit. Use Git directly for multiple unpublished commits, merges, deletions, or binary files. Publishing a new branch requires separate approval and a parent commit at an existing remote branch tip. There is no force push.

### Browser workspace

**Pull** starts with the default branch. Opening a file fetches its contents. Public reads work without signing in. You can also use a fine-grained token for a single repository. A manual token takes precedence, goes directly to GitHub and clears when the dialog closes. Grant Contents access for file operations and Pull requests write access for drafts.

Open the editor and save changes to stage them in this tab. Regular UTF-8 text files up to 128 KiB are supported. Close the editor, enter a message, choose **Prepare commit** and review highlighted lines or expand the full before and after text. **Approve preparation** keeps the draft in the tab. **Review push → Approve push** asks for a final confirmation. GitHub creates the commit and advances the branch together only if the expected branch tip still matches. Branch protection and token permissions still apply.

If a branch moves, choose **Pull and keep drafts**. HALO keeps your staged edits when other files changed. For a conflict, compare the original, the GitHub version and your draft. Choose a version or combine the text, then **Apply pull**. Cancellation keeps the old drafts. A new pull invalidates prior preparation, so review the updated diff and approve publishing separately. If a path became a link, binary or oversized file, cancel and download your draft from the editor before discarding it.

Unpublished browser changes disappear when the sync session closes. Download copies before closing if a push fails. If the network drops during publication, check GitHub before retrying. Browser changes are separate from local folders and are not passed to an agent.

## Project editor

Choose **+ → Project editor** in Workbench. Desktop connects a project folder to this chat. The folder expires after 30 minutes. Editor actions use separate Windows approvals. Opening a file does not send it to any model or save it in chat history. The website supports local copies and downloads. Use a sidebar project to open a folder in compatible browsers. Close the editor to return to your draft. Unsaved tabs prompt before closing. Closing a window or restarting the app may lose drafts.

- **Files** shows eligible text files up to 128 KiB. Browse a directory, filter its names or use **+** to create a draft. Windows excludes hidden files, sensitive names, links and unsupported file types. A directory scan checks the first 1,500 entries.
- **Changes** compares the working draft with the opened or saved text. Windows marks files edited by project agents during this connection. Open one to compare against the version before the agent changes. This comparison lasts until a manual save or disconnect. It does not compare Git branches.
- **Save** asks for approval and checks the file revision. If another process changed the file, choose **Save copy**, create a new draft and save under a different name before reopening the original. **Revert** discards unsaved edits.
- **Terminal** on Windows runs a selected supported command in the project root. It streams output, reports the exit code and offers Stop. The display limit is 64 KiB and the time limit is two minutes. It does not accept arbitrary shell input. Build and test scripts can use the network and change files outside the folder with your Windows permissions.
- **Search open tabs** scans the text already in the editor, including unsaved changes. Use **Ctrl+Shift+F** or **Find → All tabs**. Toggle **Aa** to match case. The first 100 results show the file, line and matching text. Use arrow keys and Enter to jump to a result. **Ctrl+P** finds open files by path and accepts a line suffix such as `index.html:42`. **Ctrl+G** jumps to a line in the current tab. Search never opens additional files or sends text to a model.
- **Preview** renders static HTML and Markdown. Open linked CSS files in tabs to include their styles. Scripts are disabled for file previews. In Windows you can also enter a local development address such as `localhost:3000` after starting a server. That separate sandbox allows scripts. Sites that block embedding or require same-origin storage may need an external browser.

## Windows Workbench

Choose a local Ollama model with tools or a built-in RAM or SSD model, then **+ → Project folder**. The native picker selects a local folder for up to 30 minutes. Select it again to renew. Disconnect or start a new chat to remove it. Choose a local lead model. Each agent has its own allowance of up to five tool calls. The hosted website links to Windows. The standalone CLI retains its separate excerpt and attachment workflows.

For ordinary chat, choose **+ → Set up subagents** and select a local lead. Adjust the assignments if needed, choose **Done** and send your question. No folder is required. Agents receive the current message and their assigned tasks. They have no project or command access. The lead combines their findings in chat. Normal history and incognito rules apply to your question and the lead's reply. Choose **Use solo chat** to return to a single model.

To work on files, choose **Add project folder (optional)**. Cancelling the picker keeps your chat team. Choosing a folder switches the defaults to code review and keeps your custom assignments.

The **Project folder** workflow selector defaults to one agent. Both parallel modes start with two subagents. Choose one to six under **Set up subagents** and set **Run at once** to cap parallel sessions. Give each agent its own task and select the lead model, a GGUF file, another available built-in model or an installed Ollama model with tool support. The lead gets the shared goal and brief excerpts of the findings. Subagents receive the shared goal and their own assignment. Assignments clear when you disconnect.

Workbench streams each agent's status and action count. A queued agent waits for a worker. A model wait means the loaded GGUF has fewer free slots than requested. External runtimes such as Ollama may also queue work internally. For multiple agents sharing the lead GGUF, set **Parallel slots** in **Advanced loading options** before loading.

**Browse GGUF files** adds a trusted file to the Windows session. Downloaded models also appear in the agent menus. Choose a separate file for each agent. Ollama is optional. Additional GGUF files have private local servers with separate credentials. Auto chooses RAM when a model and its working space fit within its share, otherwise it maps the file from SSD. Manual RAM and SSD options stay available. Both modes support Vulkan acceleration.

At team startup HALO probes the bundled Vulkan runtime. During a run it checks Windows memory counters about once a second and again before assigning a model. It leaves headroom and divides remaining VRAM among concurrent extra models using llama.cpp fit targets. These estimates do not enforce hard limits. The runtime decides how many layers to offload. Workbench shows the requested GPU fit or CPU path alongside the RAM or SSD mode. GPU load failures retry on CPU from SSD before inference. For less memory pressure, lower **Run at once**. The GPU checkbox only affects additional models. The loaded lead keeps its existing engine settings.

### Live memory in Workbench

**This computer** shows RAM, dedicated GPU memory across reporting adapters, and storage used on the drives holding active GGUF files. These totals include other applications. Agent rows show the model process's resident RAM, measured dedicated VRAM when available, and the size of any file mapped from SSD. Mapped pages can also occupy RAM. Count a shared model only once. The panel marks its last reading when the run ends.

When a server is released, queued agents can use the freed capacity. HALO checks whether the remaining models can benefit from more GPU memory or a move from SSD into RAM. It can reduce GPU use or move Auto models back to SSD under pressure. **Memory change pending** means HALO will check again before the next model call. **Redistributing memory** means the server is reloading. All active generations on that server must finish first. A single uninterrupted reply keeps its placement. Manual RAM and SSD choices still allow GPU adjustments. The Pi session, tool history and approvals stay in place.

Agents using the same additional file and loading mode concurrently share a server. The last active user releases it. The host checks combined memory estimates and rejects missing or changed choices. If memory is tight, reduce **Run at once** or use a smaller model.

Subagents can list folders, read files and search a named file. Their notes appear in the project activity list. A review-only lead has the same restrictions. A build lead can also request edits and commands. Native approvals appear one at a time. A denial stops the team. Single-slot engines can queue inference. Additional slots increase memory use.

Windows asks before each folder listing, file read, search, creation, edit and developer command. Search finds literal text and returns up to ten matching excerpts with line numbers. New text files must be in existing folders and cannot overwrite an existing file. Denying or closing a review stops that request. Each approved read shares up to 4,000 characters of a UTF-8 text file up to 128 KiB. The model can ask for another offset. HALO skips hidden, generated, linked and sensitive-looking names. Review ordinary files for private information before approving. A file edit replaces one unique passage from the latest approved read. HALO checks the original contents again after approval. A command invalidates previous reads for editing.

Supported commands include

- `git status --short`, `git diff --stat`, `git diff --cached --stat`, `git log -5 --oneline`
- `node --version`, `node --test`, `npm test`, and `npm run` with test, build, lint, typecheck or check
- `python -m pytest -q`, `python -m unittest discover`, `python -m unittest discover -s tests`
- `cargo check`, `cargo test`, `cargo build`, `go test ./...`, `go build ./...`, `dotnet build`, `dotnet test`

The bundled Node executable is available. Other tools require the corresponding installation. Project commands run with Windows user permissions and a two-minute timeout. Scripts can read or write outside the folder and access the network. Only approve scripts you trust. The local model and the activity view receive up to 4,096 bytes of combined command output. The file tool's path and file type limits apply to direct file actions. They cannot restrict what a script does.

## Read-only POSIX preview

Start the local Workbench on a supported POSIX machine and approve a specific folder manually:

```sh
python app.py --project-root /absolute/path/to/repo
```

Repeat `--project-root` for each folder (up to eight). HALO accepts roots only when the local process starts. Stop and restart without that root to remove access. Approve only specific repository folders you trust on a local disk.

The local API uses same-origin GETs and the explicit `X-HALO-Project: read-only` request header. Routes:

- `/api/projects`: approved IDs and display names, plus local branch and commit ID when available.
- `/api/projects/files?project=p1`: bounded relative paths and sizes (up to 200 files and eight folder levels). Some listed files with text-like filenames may still be unreadable if not UTF-8 text.
- `/api/projects/read?project=p1&path=src%2Fexample.py`: read one approved relative UTF-8 text file by explicit request, up to 128 KiB.

Use **Filter filenames** after opening a folder. It filters the already-listed relative paths in the browser; it does not search file contents or make another request. To read a file, explicitly select its preview.

HALO skips hidden files, common generated folders, sensitive-looking names, links, and items on another filesystem beneath the root. This is a filename filter, not secret scanning. Files with ordinary names can still contain private information. The endpoint doesn't execute commands or send files to any model. Git data is limited to branch and commit IDs from ordinary local `.git` metadata; no worktree indirection, remotes, hooks, repository writes, or version-control commands. No absolute paths are included in responses.
