/* GitHub session data lives only while the sync dialog is open. No model tools. */
function openGitHubSync(project, rememberFolder) {
  const dialog = document.getElementById("github-sync");
  const get = id => document.getElementById("sync-"+id);
  const repo = project.repo;
  if (privateChat || busy || dialog.open || !validProjectRepo(repo)) return;
  const desktop = !documentUI("choose-project").hidden;
  const status = (text, error=false) => {
    get("status").textContent = text;
    get("status").dataset.error = error;
  };
  let folder, state, pending = false, prepared, review, tree = new Map();
  const changes = new Map();
  const api = async (path, body) => {
    const token = get("token").value.trim();
    const headers = {Accept:"application/vnd.github+json"};
    if (body) headers["Content-Type"] = "application/json";
    if (token) headers.Authorization = "Bearer "+token;
    const url = body ? "https://api.github.com/graphql" : "https://api.github.com/repos/"+repo+path;
    const response = await fetch(url,{headers,method:body?"POST":"GET",body:body?JSON.stringify(body):undefined,
      cache:"no-store",credentials:"omit",redirect:"error",referrerPolicy:"no-referrer",signal:AbortSignal.timeout(60000)});
    if (!response.ok) throw Error("GitHub returned "+response.status+". Check the repository, token permissions and branch rules.");
    return response.json();
  };
  async function pull() {
    if (changes.size) throw Error("Publish your staged changes or close this session before pulling.");
    if (!window.confirm("Read the default branch of "+repo+" from GitHub? Files download when opened.")) return;
    const info = await api("");
    if (info.full_name?.toLowerCase() !== repo.toLowerCase()) throw Error("Check the repository name and reconnect.");
    const branch = info.default_branch;
    const tip = await api("/commits/"+encodeURIComponent(branch));
    const listing = await api("/git/trees/"+tip.commit.tree.sha+"?recursive=1");
    if (listing.truncated) throw Error("This repository is too large for browser sync. Use HALO Desktop.");
    tree = new Map(listing.tree.map(entry => [entry.path,entry]));
    state = {branch,head:tip.sha};
    status("Ready. Open the editor to make changes.");
  }
  function eligible(path) {
    return path.split("/").every(part => part && !part.startsWith(".") &&
      !/[\x00-\x1f\u202a-\u202e\u2066-\u2069]/.test(part) &&
      !/^(node_modules|credentials|secrets?|id_rsa|private|password|token)([._-]|$)/i.test(part));
  }
  async function remote({action,path,text,revision}) {
    if (!dialog.open || desktop || privateChat) throw Error("Reopen GitHub sync.");
    if (action === "list") {
      const prefix = path ? path+"/" : "";
      const items = new Set();
      for (const [name,entry] of tree) {
        if (!name.startsWith(prefix) || !eligible(name)) continue;
        const leaf = name.slice(prefix.length);
        if (leaf.includes("/")) continue;
        if (entry.type === "tree") items.add(leaf+"/");
        if (entry.mode === "100644" && entry.size <= 131072) items.add(leaf);
      }
      for (const name of changes.keys()) if (name.startsWith(prefix) && !name.slice(prefix.length).includes("/"))
        items.add(name.slice(prefix.length));
      return {items:[...items].sort(),commands:[]};
    }
    const entry = tree.get(path);
    if (!eligible(path) || (entry && (entry.mode !== "100644" || entry.size > 131072)))
      throw Error("Choose a regular text file up to 128 KiB.");
    if (action === "read") {
      if (changes.has(path)) return {text:changes.get(path).text,revision:entry?.sha || null};
      const data = await api("/git/blobs/"+entry.sha);
      const bytes = Uint8Array.from(atob(data.content),c => c.charCodeAt(0));
      const value = new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(bytes);
      if (value.includes("\0")) throw Error("Select a UTF-8 text file.");
      entry.original = value;
      return {text:value,revision:entry.sha};
    }
    if (action !== "save" || (entry && (typeof entry.original !== "string" || entry.sha !== revision)))
      throw Error("Reopen the original file before editing.");
    if (new Blob([text]).size > 131072 || text.includes("\0")) throw Error("Use plain text up to 128 KiB.");
    if (entry?.original.includes("\r\n")) text = text.replace(/\r?\n/g,"\r\n");
    if (entry && text === entry.original) changes.delete(path);
    else changes.set(path,{text,original:entry?.original || ""});
    prepared = review = null;
    render();
    return {revision:entry?.sha || null};
  }
  async function native(action, extra={}) {
    if (!folder || folder !== projectFolder) throw Error("Choose the checkout again.");
    const result = await folderRequest({sync:folder.id,repo,action,branch:state?.branch,head:state?.head,...extra});
    state = result;
    rememberFolder(folder.path);
    if (action === "commit") get("message").value = "";
    status(({clone:"Cloned into the selected folder.",pull:"Local checkout is up to date.",
      status:result.dirty ? "Select eligible new or modified text files to commit." : "Clean working tree.",
      commit:"Committed locally. Review push to publish.",push:"Pushed to GitHub."})[action]);
  }
  async function connect(action) {
    if (action === "status" && projectFolder?.path && project.folders?.includes(projectFolder.path)
        && Date.now() < projectFolder.expiresAt && !folder) {
      folder = projectFolder;
      try { return await native("status"); }
      catch (error) { folder = null; throw error; }
    }
    if (projectFolder && !window.confirm("Disconnect the current folder and choose a checkout for "+repo+"?")) return;
    if (projectFolder) disconnectProject();
    state = folder = null;
    const selected = await chooseProject(false,true);
    if (!selected) return status("No folder selected. Remove attachments or finish prompt editing before connecting.");
    folder = selected;
    try { await native(action); }
    catch (e) { disconnectProject(); folder = null; throw e; }
  }
  function render() {
    const block = get("changes");
    block.replaceChildren();
    get("location").textContent = state ? [folder?.path,state.branch+" · "+state.head.slice(0,12)].filter(Boolean).join(" · ") : "";
    get("clone").hidden = get("connect").hidden = !desktop;
    get("connect").textContent = desktop && !folder && projectFolder?.path && project.folders?.includes(projectFolder.path)
      && Date.now() < projectFolder.expiresAt ? "Use connected folder" : "Choose checkout";
    get("refresh").hidden = !desktop || !state;
    get("pull").hidden = desktop && !state;
    get("edit").hidden = !state;
    get("caption").hidden = get("commit").hidden = !state;
    get("push").hidden = !state || (!desktop && !prepared);
    get("push").textContent = review === "push" ? "Approve push" : "Review push";
    get("commit").textContent = review === "prepare" ? "Approve preparation" : desktop ? "Review commit" : "Prepare commit";
    for (const file of desktop ? state?.files || [] : changes.keys()) {
      const row = element("label","");
      const input = element("input","");
      input.type = "checkbox";
      input.value = file;
      input.checked = !desktop;
      input.disabled = !desktop;
      row.append(input,file);
      block.append(row);
    }
    if (review) {
      block.append(element("strong","",review === "push" ? "Publish these changes to "+repo+" · "+state.branch+"?" :
        "Review changes in this tab before preparing the commit."));
      block.append(element("p","","Commit message: " + get("message").value.trim()));
      for (const [path,change] of changes) {
        block.append(element("p","",path),element("pre","","Before\n"+change.original+"\n\nAfter\n"+change.text));
      }
    }
  }
  function bind(id, action) {
    get(id).onclick = async () => {
      if (pending || privateChat || busy) return;
      pending = true;
      dialog.querySelector(".settings-body").inert = true;
      status(desktop ? "Check Windows for the approval request…" : "Working…");
      try { await action(); }
      catch (e) { status(e.message || "Sync failed. Check the branch before retrying.",true); }
      finally {
        pending = false;
        dialog.querySelector(".settings-body").inert = false;
        if (id !== "edit" && id !== "commit") render();
      }
    };
  }
  bind("clone",() => connect("clone"));
  bind("connect",() => connect("status"));
  bind("refresh",() => native("status"));
  bind("pull",() => desktop ? native("pull") : pull());
  bind("edit",() => {
    const editor = documentUI("project-editor");
    editor.addEventListener("close",() => {
      status(desktop ? "Refresh changes after saving files." : changes.size+" file(s) staged in this tab.");
      render();
    },{once:true});
    documentUI("open-editor").dispatchEvent(new CustomEvent("projectopen",{detail:desktop ? {} : {github:{name:repo,remote}}}));
  });
  bind("commit",async () => {
    const message = get("message").value.trim();
    if (!message) throw Error("Enter a commit message.");
    if (desktop) {
      const files = [...get("changes").querySelectorAll("input:checked")].map(input => input.value);
      if (!files.length) throw Error("Select at least one changed file.");
      await native("commit",{message,files});
    } else {
      if (!changes.size) throw Error("Save a change in the editor first.");
      if (review !== "prepare") {
        review = "prepare";
        status("Review the before and after text, then approve preparation.");
      } else {
        prepared = message;
        review = null;
        status("Prepared in this tab. Nothing has been sent to GitHub.");
      }
    }
    render();
  });
  bind("push",async () => {
    if (desktop) return native("push");
    if (!prepared || prepared !== get("message").value.trim()) throw Error("Prepare your changes first.");
    if (review !== "push") { review = "push"; status("Review the destination and changes before publishing."); return; }
    if (!get("token").value.trim()) throw Error("Enter a fine-grained token with Contents read and write access for this repository.");
    if (!window.confirm("Create and publish “"+prepared+"” on "+repo+" · "+state.branch+"?")) {
      review = null; return status("Push cancelled.");
    }
    const additions = Array.from(changes,([path,{text}]) => {
      let binary = "";
      for (const byte of new TextEncoder().encode(text)) binary += String.fromCharCode(byte);
      return {path,contents:btoa(binary)};
    });
    const result = await api("",{query:"mutation Publish($input:CreateCommitOnBranchInput!){createCommitOnBranch(input:$input){commit{oid}}}",
      variables:{input:{branch:{repositoryNameWithOwner:repo,branchName:state.branch},expectedHeadOid:state.head,
        message:{headline:prepared},fileChanges:{additions}}}});
    const oid = result.data?.createCommitOnBranch?.commit?.oid;
    if (!oid) throw Error("GitHub declined the update. Check branch protection, write permission and whether the branch moved. Download drafts before closing.");
    state = prepared = review = null;
    changes.clear();
    tree.clear();
    get("message").value = "";
    status("Published "+oid.slice(0,12)+". Pull again to continue.");
  });
  get("message").oninput = () => {
    if (!desktop && (prepared || review)) { prepared = review = null; render(); }
  };
  function canClose() {
    return !pending && (!changes.size || window.confirm("Discard the unpublished changes in this tab?"));
  }
  get("close").onclick = () => { if (canClose()) dialog.close(); };
  dialog.oncancel = event => { if (!canClose()) event.preventDefault(); };
  const warn = event => { if (pending || changes.size) { event.preventDefault(); event.returnValue = ""; } };
  window.addEventListener("beforeunload",warn);
  dialog.onclose = () => {
    window.removeEventListener("beforeunload",warn);
    get("token").value = get("message").value = "";
    changes.clear();
    tree.clear();
    state = prepared = review = null;
    folder = null;
    get("repo").textContent = "";
    status("");
    render();
    for (const button of dialog.querySelectorAll("button")) button.onclick = null;
    get("message").oninput = dialog.oncancel = dialog.onclose = null;
  };
  get("repo").textContent = repo;
  get("auth").hidden = desktop;
  get("help").textContent = desktop ?
    "Use a trusted folder. Installed Git uses your credentials and repository hooks. Windows asks before each sync action. Close this panel to work with local agents." :
    "Pull loads the default branch. Edits stay in this tab until you approve publishing. A fine-grained token goes directly to GitHub and clears when this dialog closes.";
  status("");
  render();
  dialog.showModal();
}
