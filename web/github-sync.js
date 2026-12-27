let githubSignedIn = false;

async function githubGateway(payload) {
  const response = await fetch("/api/github",{method:"POST",headers:{"Content-Type":"application/json","X-HALO-GitHub":"1"},
    body:JSON.stringify(payload),redirect:"error",cache:"no-store",signal:AbortSignal.timeout(45000)});
  if (response.status===401) githubSignedIn=false;
  const result = await response.json().catch(()=>({error:"Use the hosted Workbench for GitHub sign-in."}));
  if (!response.ok || result.error) throw Error(result.error || "GitHub sync failed.");
  if (typeof result.signedIn==="boolean") githubSignedIn=result.signedIn;
  return result;
}

function githubAccountControls(dialog,repoInput,nameInput) {
  const desktop = !documentUI("choose-project").hidden;
  const box=element("div","github-account");
  const note=element("small","field-note");
  note.setAttribute("role","status");
  const scope=element("select","");
  scope.setAttribute("aria-label","GitHub access");
  scope.add(new Option("Public repositories","public"));
  scope.add(new Option("Include private repositories (full repo access)","private"));
  const choices=element("select","");
  choices.setAttribute("aria-label","Choose GitHub repository");
  choices.hidden=true;
  choices.onchange=()=>{
    if (!choices.value) return;
    repoInput.value=choices.value;
    if (!nameInput.value.trim()) nameInput.value=choices.value.split("/")[1];
    repoInput.dispatchEvent(new Event("input",{bubbles:true}));
  };
  let page=1;
  function button(text,run) {
    const b=element("button","chip-button",text);
    b.type="button";
    b.onclick=async()=>{
      if (box.dataset.busy || privateChat) return;
      box.dataset.busy="yes";
      note.textContent="Connecting…";
      try { await run(); }
      catch (error) { note.textContent=error.message; }
      finally { delete box.dataset.busy; update(); }
    };
    return b;
  }
  async function list(n) {
    const data=desktop ? await folderRequest({action:"github-repos",page:n}) : await githubGateway({page:n});
    if (!desktop) githubSignedIn=true;
    if (n===1) choices.replaceChildren(new Option("Choose repository…",""));
    for (const r of data.repos) choices.add(new Option(r.name+(r.private?" · Private":""),r.name));
    page=n;
    choices.hidden=false;
    more.hidden=data.repos.length<100;
    note.textContent=(data.login ? "@"+data.login+" · " : "")+(choices.length-1)+" repositories";
  }
  const login=button("Sign in with GitHub",async()=>{
    if (desktop) {
      await folderRequest({action:"github-login"});
      note.textContent="Finish GitHub CLI sign-in, then choose My repositories.";
      return;
    }
    const start=await githubGateway({action:"start",privateRepos:scope.value==="private"});
    const link=element("a","","Open GitHub");
    link.href="https://github.com/login/device";
    link.target="_blank";
    link.rel="noopener noreferrer";
    note.replaceChildren(link," and enter ",element("strong","",start.code),". Keep this panel open.");
    let delay=Math.max(5,start.interval||5);
    while (dialog.open && box.isConnected) {
      await new Promise(done=>setTimeout(done,delay*1000));
      if (!dialog.open || !box.isConnected) return;
      const result=await githubGateway({action:"poll"});
      if (result.slow) delay+=5;
      if (!result.signedIn) continue;
      note.textContent="Connected to GitHub.";
      if (repoInput && dialog.open && box.isConnected) await list(1);
      return;
    }
  });
  const logout=button("Disconnect GitHub",async()=>{
    await githubGateway({action:"disconnect"});
    choices.replaceChildren();
    more.hidden=choices.hidden=true;
    note.textContent="Disconnected in this browser.";
  });
  const mine=button("My repositories",()=>list(1));
  const more=button("Load more repositories",()=>list(page+1));
  more.hidden=true;
  function update() {
    login.hidden=!desktop && githubSignedIn;
    scope.hidden=desktop || githubSignedIn;
    logout.hidden=desktop || !githubSignedIn;
    mine.hidden=!desktop && !githubSignedIn;
  }
  box.append(scope,login,logout);
  if (repoInput) box.append(mine,choices,more);
  box.append(note);
  update();
  if (!desktop && location.protocol==="https:") {
    login.disabled=true;
    githubGateway({action:"session"}).then(update).catch(()=>{}).finally(()=>{login.disabled=false;});
  }
  return box;
}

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
  let comparison = null, selectionKey;
  const changes = new Map();
  const api = async (path, body) => {
    const token = get("token").value.trim();
    if (!token && githubSignedIn) return githubGateway({repo,path,body});
    const headers = {Accept:"application/vnd.github+json"};
    if (body) headers["Content-Type"] = "application/json";
    if (token) headers.Authorization = "Bearer "+token;
    const url = body && !path ? "https://api.github.com/graphql" : "https://api.github.com/repos/"+repo+path;
    const response = await fetch(url,{headers,method:body?"POST":"GET",body:body?JSON.stringify(body):undefined,
      cache:"no-store",credentials:"omit",redirect:"error",referrerPolicy:"no-referrer",signal:AbortSignal.timeout(60000)});
    if (!response.ok) throw Error("GitHub returned "+response.status+". Check the repository, token permissions and branch rules.");
    return response.json();
  };
  async function readBlob(entry) {
    const data = await api("/git/blobs/"+entry.sha);
    const bytes = Uint8Array.from(atob(data.content),c => c.charCodeAt(0));
    try {
      const value = new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(bytes);
      return value.includes("\0") ? null : value;
    } catch { return null; }
  }
  function draftText(text, original) {
    if (original?.includes("\r\n")) text = text.replace(/\r?\n/g,"\r\n");
    if (new Blob([text]).size > 131072 || text.includes("\0")) throw Error("Use plain text up to 128 KiB.");
    return text;
  }

  // Only the working copy changes until the user accepts the whole pull.
  async function refreshDrafts(incoming, head) {
    const drafts = new Map(changes), conflicts = [];
    for (const [path, draft] of changes) {
      const before = tree.get(path), after = incoming.get(path);
      const parents = path.split("/").slice(0,-1);
      const blocked = parents.some((_,i)=>incoming.get(parents.slice(0,i+1).join("/"))?.type !== "tree")
        || (after && (after.mode !== "100644" || after.size > 131072));
      if (!blocked && before?.sha === after?.sha) {
        if (after) after.original = draft.original;
        continue;
      }
      if (after && !blocked) {
        after.original = await readBlob(after);
        if (after.original === draft.text) {
          drafts.delete(path);
          continue;
        }
      }
      conflicts.push({path,draft,after,blocked:blocked || after?.original === null});
    }
    if (!conflicts.length) return drafts;
    const modal = element("dialog","settings-dialog sync-conflicts");
    modal.setAttribute("aria-labelledby","sync-conflict-heading");
    const title = element("h2","","Resolve changes");
    title.id = "sync-conflict-heading";
    const header = element("header","dialog-head");
    header.append(title);
    const body = element("div","settings-body");
    body.append(element("strong","",repo+" · "+state.branch+" · "+head.slice(0,12)),
      element("p","field-note","Choose what to keep in this tab. Applying a pull never publishes changes."));
    const apply = element("button","button button-primary compact","Apply pull");
    const cancel = element("button","chip-button","Cancel pull");
    const errors = element("p","field-note");
    errors.setAttribute("role","alert");
    const choices = [];
    for (const {path,draft,after,blocked} of conflicts) {
      const file = element("section","sync-conflict");
      file.append(element("strong","",path));
      if (tree.has(path)) {
        const base = element("details","");
        base.append(element("summary","","Original version"),element("pre","",draft.original));
        file.append(base);
      }
      if (blocked) file.append(element("p","field-note","This path no longer supports text edits. Cancel to download your draft from the editor before discarding it."));
      else if (after) file.append(element("strong","","GitHub version"),element("pre","",after.original));
      else file.append(element("p","field-note","Deleted on GitHub. Keeping a draft will recreate the file."));
      file.append(element("strong","","Your draft"),element("pre","",draft.text));
      const choice = element("select","");
      choice.setAttribute("aria-label","Resolution for "+path);
      choice.add(new Option("Choose a version…",""));
      if (!blocked) {
        choice.add(new Option(after ? "Keep my draft" : "Recreate from my draft","mine"));
        choice.add(new Option("Combine edits manually","merge"));
      }
      choice.add(new Option("Use GitHub and discard my draft","remote"));
      const edit = element("textarea","");
      edit.setAttribute("aria-label","Combined text for "+path);
      edit.value = draft.text;
      edit.spellcheck = false;
      edit.hidden = true;
      choice.onchange = () => {
        edit.hidden = choice.value !== "merge";
        apply.disabled = choices.some(item=>!item.choice.value);
        if (!edit.hidden) edit.focus();
      };
      choices.push({path,draft,after,choice,edit});
      file.append(choice,edit);
      body.append(file);
    }
    apply.disabled = true;
    const controls = element("div","skill-tools");
    controls.append(cancel,apply);
    body.append(errors,controls);
    modal.append(header,body);
    dialog.append(modal);
    cancel.onclick = () => modal.close();
    apply.onclick = () => {
      try {
        for (const {path,draft,after,choice,edit} of choices) {
          if (!choice.value) return;
          const text = choice.value === "merge" ? draftText(edit.value,after?.original) : draft.text;
          if (choice.value === "remote" || text === after?.original) drafts.delete(path);
          else drafts.set(path,{text,original:after?.original ?? ""});
        }
        modal.close("apply");
      } catch (error) { errors.textContent = error.message; }
    };
    const closed = new Promise(resolve=>modal.onclose=resolve);
    modal.showModal();
    await closed;
    modal.remove();
    return modal.returnValue === "apply" ? drafts : null;
  }

  async function pull(requested) {
    if (changes.size && requested) throw Error("Finish your current drafts before switching branches.");
    const detail = changes.size ? "Check staged files against GitHub and keep your drafts in this tab?" : "Files download when opened.";
    if (!window.confirm("Read "+(requested||state?.branch||"the default branch")+" of "+repo+" from GitHub? "+detail)) return status("Cancelled.");
    const info = await api("");
    if (info.full_name?.toLowerCase() !== repo.toLowerCase()) throw Error("Check the repository name and reconnect.");
    const branch = requested || state?.branch || info.default_branch;
    const refs = await api("/branches?per_page=100");
    const tip = await api("/commits/"+encodeURIComponent(branch));
    const listing = await api("/git/trees/"+tip.commit.tree.sha+"?recursive=1");
    if (listing.truncated) throw Error("This repository is too large for browser sync. Use HALO Desktop.");
    const incoming = new Map(listing.tree.map(entry => [entry.path,entry]));
    const staged = changes.size;
    if (staged && tip.sha !== state.head) {
      prepared = review = null;
      state.stale = true;
    }
    const drafts = await refreshDrafts(incoming,tip.sha);
    if (!drafts) return status("Pull cancelled. All previous drafts are intact.");
    tree = incoming;
    changes.clear();
    for (const [path,draft] of drafts) changes.set(path,draft);
    prepared = comparison = review = null;
    state = {branch,head:tip.sha,branches:[...new Set([branch,...refs.map(r=>r.name)])]};
    get("base").value=info.default_branch;
    get("link").hidden=true;
    status(!staged ? "Ready. Open the editor to make changes." : changes.size ?
      "Pulled. "+changes.size+" draft(s) kept in this tab. Review and prepare again." : "Up to date. No unpublished differences.");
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
      if (changes.has(path)) return {text:changes.get(path).text,previous:changes.get(path).original,revision:entry?.sha || null};
      const value = await readBlob(entry);
      if (value === null) throw Error("Select a UTF-8 text file.");
      entry.original = value;
      return {text:value,revision:entry.sha};
    }
    if (action !== "save" || (entry && (typeof entry.original !== "string" || entry.sha !== revision)))
      throw Error("Reopen the original file before editing.");
    text = draftText(text,entry?.original);
    if (entry && text === entry.original) changes.delete(path);
    else changes.set(path,{text,original:entry?.original || ""});
    prepared = review = null;
    render();
    return {revision:entry?.sha || null};
  }
  async function native(action, extra={}) {
    if (!folder || folder !== projectFolder) throw Error("Choose the checkout again.");
    const result = await folderRequest({sync:folder.id,repo,action,branch:state?.branch,head:state?.head,...extra});
    if (result.cancelled) return status("Cancelled.");
    if (result.checkout) {
      projectFolder = folder = {...result.checkout,expiresAt:Date.now()+1800000};
      documentUI("project-name").textContent=folder.name;
    }
    if (state?.branch!==result.branch) {
      get("link").hidden=true;
      get("name").value="";
    }
    state = result;
    if (result.pr) showPR(result.pr);
    rememberFolder(folder.path);
    if (action === "commit") get("message").value = "";
    status(({clone:"Cloned into the selected folder.",pull:"Local checkout is up to date.",
      status:result.dirty ? "Select eligible new or modified text files to commit." : "Clean working tree.",
      commit:"Committed locally. Review push to publish.",push:"Pushed to GitHub.",
      branch:"Local branch created.",switch:"Branch switched.",worktree:"Connected to the new worktree.",pr:"Draft pull request opened."})[action]);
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
    const nextKey = desktop && folder && state && [folder.id,state.head,state.branch].join(":");
    const selected = new Set(nextKey && nextKey === selectionKey
      ? [...block.querySelectorAll("input:checked")].map(input=>input.value) : []);
    selectionKey = nextKey;
    block.replaceChildren();
    get("location").textContent = state ? [folder?.path,state.branch+" · "+state.head.slice(0,12)].filter(Boolean).join(" · ") : "";
    get("clone").hidden = get("connect").hidden = !desktop;
    get("connect").textContent = desktop && !folder && projectFolder?.path && project.folders?.includes(projectFolder.path)
      && Date.now() < projectFolder.expiresAt ? "Use connected folder" : "Choose checkout";
    get("refresh").hidden = !desktop || !state;
    get("pull").hidden = desktop && !state;
    get("pull").textContent = !desktop && changes.size ? "Pull and keep drafts" : "Pull";
    get("commit").disabled = !!state?.stale;
    get("branches").hidden=get("request").hidden=!state;
    get("worktree").hidden=!desktop;
    get("branch-help").textContent=desktop ? "Switch local branches or choose an empty folder for an isolated checkout of the current commit." :
      "Creates a branch on GitHub. For isolated filesystem worktrees, use Windows.";
    get("refs").replaceChildren(...(state?.branches||[]).map(name=>new Option(name,name,false,name===state.branch)));
    get("edit").hidden = !state || !!state.needsPull;
    get("caption").hidden = get("commit").hidden = !state;
    get("push").hidden = !state || (!desktop && !prepared);
    get("push").textContent = review === "push" ? "Approve push" : "Review push";
    get("commit").textContent = review === "prepare" ? "Approve preparation" : desktop ? "Review commit" : "Prepare commit";
    for (const file of desktop ? state?.files || [] : changes.keys()) {
      const row = element("label","");
      const input = element("input","");
      input.type = "checkbox";
      input.value = file;
      input.checked = !desktop || selected.has(file);
      input.disabled = !desktop;
      row.append(input,file);
      block.append(row);
    }
    get("pr").textContent = review === "pr" ? "Approve draft pull request" : "Review draft pull request";
    if (!review) return;
    const pr = review === "pr";
    block.append(element("strong","",pr ? "Review draft pull request" :
      review === "push" ? "Review publication" : "Review commit preparation"),
      element("p","",repo+" · Browser workspace"),
      element("p","","Source · "+state.branch+" · "+state.head),
      element("p","","Target · "+(pr ? comparison.base+" · "+comparison.target : state.branch+" · "+state.head)),
      element("p","field-note","Tests · Not run in this browser. Check results independently before approval."));
    if (pr) {
      block.append(element("p","",comparison.title),element("pre","",comparison.description));
      for (const file of comparison.files) {
        block.append(element("p","",file.status+" · "+(file.previous_filename ? file.previous_filename+" → " : "")+file.filename),
          element("pre","",file.patch));
      }
    } else {
      block.append(element("p","","Commit message: " + get("message").value.trim()));
      for (const [path,change] of changes) {
        const diff = element("pre","sync-diff");
        renderProjectDiff(diff,change.original,change.text,tree.has(path) ? "GitHub" : "a new file");
        const full = element("details","");
        full.append(element("summary","","Full before and after"),element("pre","","Before\n"+change.original+"\n\nAfter\n"+change.text));
        block.append(element("p","",path),diff,full);
      }
    }
    const back = element("button","chip-button","Back to editing");
    back.type = "button";
    back.onclick = () => {
      review = comparison = null;
      render();
      get(pr ? "title-input" : "message").focus();
      status("Review closed. Your draft is still here.");
    };
    block.append(back);
  }
  function bind(id, action) {
    get(id).onclick = async () => {
      if (pending || privateChat || busy) return;
      pending = true;
      dialog.querySelector(".settings-body").inert = true;
      status(desktop ? "Check Windows for the approval request…" : "Working…");
      try { await action(); }
      catch (e) {
        if (!desktop && id === "push") prepared = review = null;
        status(e.message || "Sync failed. Check the branch before retrying.",true);
      }
      finally {
        pending = false;
        dialog.querySelector(".settings-body").inert = false;
        if (id !== "edit" && id !== "commit") render();
        if (review && ["pr","commit","push"].includes(id)) {
          get("changes").querySelector("strong")?.scrollIntoView({block:"nearest"});
        }
      }
    };
  }
  function showPR(number) {
    if (!Number.isInteger(number)) throw Error("Check GitHub for the pull request.");
    const link=get("link");
    link.href="https://github.com/"+repo+"/pull/"+number;
    link.textContent="Open draft #"+number;
    link.hidden=false;
  }
  function requireLogin() {
    if (!githubSignedIn && !get("token").value.trim()) throw Error("Sign in with GitHub first.");
  }
  bind("switch",()=>{
    const name=get("refs").value;
    if (name===state.branch) return status("Already on this branch.");
    return desktop ? native("switch",{name}) : pull(name);
  });
  for (const action of ["branch","worktree"]) bind(action,async()=>{
    const name=get("name").value.trim();
    if (!/^[\w][\w./-]{0,199}$/.test(name) || name.includes("..")) throw Error("Enter a valid new branch name.");
    if (desktop) return native(action,{name});
    requireLogin();
    if (action!=="branch" || changes.size) throw Error("Publish or discard staged changes first.");
    if (!confirm("Create "+repo+" · "+name+" on GitHub from "+state.branch+" at "+state.head+"?")) return status("Cancelled.");
    await api("/git/refs",{ref:"refs/heads/"+name,sha:state.head});
    comparison = review = null;
    state.branch=name;
    state.branches.push(name);
    get("link").hidden=true;
    get("name").value="";
    status("Created and switched to "+name+".");
  });
  bind("pr",async()=>{
    const title=get("title-input").value.trim(), base=get("base").value.trim(), description=get("description").value;
    if (!title || !base || base===state.branch) throw Error("Enter a title and a different base branch.");
    if (desktop) return native("pr",{title,base,description});
    requireLogin();
    if (changes.size) throw Error("Publish your edits first.");
    if (!/^[\w][\w./-]{0,199}$/.test(base) || base.includes("..")) throw Error("Enter a valid base branch.");
    const tips = () => Promise.all([state.branch,base].map(name=>api("/commits/"+encodeURIComponent(name))));
    if (review !== "pr") {
      const [source,destination] = await tips();
      if (source.sha !== state.head) throw Error("The source branch moved. Pull and review the new commit.");
      const target = destination.sha;
      const {files} = await api("/compare/"+target+"..."+state.head);
      if (!files?.length || files.length>=300 || files.some(file => !file.patch ||
          file.patch.split("\n").filter(line=>/^[+-]/.test(line)).length !== file.changes ||
          /[\u202a-\u202e\u2066-\u2069]/.test(file.filename+file.patch+(file.previous_filename||""))))
        throw Error("A complete text diff is unavailable. Review this comparison on GitHub.");
      comparison = {base,target,title,description,files};
      review = "pr";
      status("Check both branch revisions and every file before approving.");
      return;
    }
    const snapshot = comparison;
    comparison = review = null;
    if (snapshot.base!==base || snapshot.title!==title || snapshot.description!==description)
      throw Error("The draft changed. Review it again.");
    if (!confirm("Open a draft pull request on "+repo+"?\n"+state.branch+" · "+state.head+" → "+base+" · "+snapshot.target+"\n\n"+title))
      return status("Cancelled.");
    const [source,destination] = await tips();
    if (source.sha!==state.head || destination.sha!==snapshot.target)
      throw Error("A branch moved. Review the new comparison before approving.");
    const result=await api("/pulls",{title,base,head:state.branch,body:description,draft:true});
    showPR(result.number);
    status("Draft pull request opened.");
  });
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
        status("Check the highlighted changes, then approve preparation.");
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
    requireLogin();
    if (!window.confirm("Create and publish “"+prepared+"” on "+repo+" · "+state.branch+"?")) {
      review = null; return status("Push cancelled.");
    }
    const tip = await api("/commits/"+encodeURIComponent(state.branch));
    if (tip.sha !== state.head) {
      prepared = review = null;
      state.stale = true;
      throw Error("The branch moved. Choose Pull and keep drafts to review the latest changes.");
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
    if (!oid) throw Error("GitHub declined the update. Check branch protection, write permission and whether the branch moved. Pull and keep drafts to check the current version.");
    state.head=oid;
    state.needsPull=true;
    prepared = review = null;
    changes.clear();
    tree.clear();
    get("message").value = "";
    status("Published "+oid.slice(0,12)+". Pull again to continue.");
  });
  for (const id of ["title-input","description","base"]) get(id).oninput = () => {
    if (review === "pr") { comparison = review = null; render(); }
  };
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
    for (const id of ["title-input","description","base"]) get(id).oninput = null;
    get("message").oninput = dialog.oncancel = dialog.onclose = null;
  };
  get("repo").textContent = repo;
  get("account").replaceChildren();
  if (!desktop) get("account").append(githubAccountControls(dialog));
  get("branches").open=get("request").open=false;
  get("link").hidden=true;
  get("base").value="main";
  for (const field of ["name","title-input","description"]) get(field).value="";
  get("auth").hidden = desktop;
  get("help").textContent = desktop ?
    "Use a trusted folder. Installed Git uses your credentials and repository hooks. Windows asks before each sync action. Close this panel to work with local agents." :
    "Pull loads the selected branch or the default on first use. Edits stay in this tab until you approve publishing. A fine-grained token goes directly to GitHub and clears when this dialog closes.";
  status("");
  render();
  dialog.showModal();
}
