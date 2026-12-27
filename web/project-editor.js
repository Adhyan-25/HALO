/* Project editor is deliberately separate from chat, agent context and saved history. */
// Bounded lookahead keeps comparisons responsive on large or repetitive files.
function renderProjectDiff(pane, before, after, source) {
  const old = before ? before.split("\n") : [], next = after ? after.split("\n") : [];
  const parts = [];
  let i = 0, j = 0, plus = 0, minus = 0;
  function add(kind, line) {
    if (parts.at(-1)?.kind !== kind) parts.push({kind, lines:[]});
    parts.at(-1).lines.push(line);
  }
  while (i < old.length || j < next.length) {
    if (old[i] === next[j]) { add("context", "  " + old[i++]); j++; continue; }
    let remove = 1, insert = 1;
    for (let k=1; k<=80; k++) {
      if (i+k < old.length && old[i+k] === next[j]) { remove=k; insert=0; break; }
      if (j+k < next.length && next[j+k] === old[i]) { insert=k; remove=0; break; }
      if (i+k < old.length && old[i+k] === next[j+k]) { insert=remove=k; break; }
    }
    while (remove-- && i < old.length) { add("removed","- " + old[i++]); minus++; }
    while (insert-- && j < next.length) { add("added","+ " + next[j++]); plus++; }
  }
  pane.append(element("strong", "", "+" + plus + "  −" + minus + "  ·  Compared with " + source));
  for (const part of parts) {
    const rows = part.lines;
    if (part.kind === "context" && rows.length > 8) rows.splice(3,rows.length-6,"  ⋯");
    pane.append(element("div",part.kind,rows.join("\n") || " "));
  }
}

(() => {
  const dialog = document.getElementById("project-editor");
  const ui = id => document.getElementById("ed-" + id);
  const narrow = () => matchMedia("(max-width: 949px)").matches;
  const changed = new Set();
  const tabs = new Map(), text = ui("text");
  let project, current, directory = "", items = [], pending = false, terminal, address, previewTimer;
  const modified = file => file.draft || file.value !== file.original;
  const label = file => file.path.split("/").pop();
  // Directory handles live only until the editor closes. Ask for the exact save destination.
  async function browserFile(body) {
    const parts = body.path.split("/").filter(Boolean);
    const filename = body.action === "list" ? "" : parts.pop();
    let dir = project.directory;
    for (const part of parts) dir = await dir.getDirectoryHandle(part);
    const eligible = name => !name.startsWith(".") && !/^(node_modules|credentials|secrets?|id_rsa)(\.|$)/i.test(name);
    const textFile = name => eligible(name) && /\.(txt|md|markdown|html?|css|js|jsx|ts|tsx|mjs|cjs|py|json|yaml|yml|toml|csv|rs|go|java|cpp|h|c|xml|sql|sh|vue|svelte)$/i.test(name);
    if (body.action === "list") {
      const items = [];
      let count = 0;
      for await (const [name,handle] of dir.entries()) {
        if (++count > 1500) break;
        if (handle.kind === "directory" && eligible(name)) items.push(name+"/");
        else if (handle.kind === "file" && textFile(name)) items.push(name);
      }
      return {items:items.sort(),commands:[]};
    }
    if (!textFile(filename)) throw Error("Choose a supported text filename, such as notes.md.");
    async function read(handle) {
      const file = await handle.getFile();
      if (file.size > 131072) throw Error("Choose a file up to 128 KiB.");
      const value = new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
      if (value.includes("\0")) throw Error("Choose a plain text file.");
      return value;
    }
    if (body.action === "read") {
      const text = await read(await dir.getFileHandle(filename));
      return {text,revision:text};
    }
    if (new Blob([body.text]).size > 131072) throw Error("Keep the file under 128 KiB.");
    const handle = await window.showSaveFilePicker({startIn:dir,suggestedName:filename});
    const path = await dir.resolve(handle);
    if (path?.length !== 1 || path[0] !== filename) throw Error("Choose the matching filename in the current folder.");
    const before = await read(handle);
    if (before !== (body.revision ?? "")) throw Error("The file changed or already exists. Review it before saving.");
    const stream = await handle.createWritable();
    try { await stream.write(body.text); await stream.close(); }
    catch (e) { await stream.abort().catch(() => {}); throw e; }
    return {revision:body.text};
  }
  const native = body => project.remote ? project.remote(body) : project.directory ? browserFile(body) : folderRequest({ editor: project.id, ...body });
  const status = (message, error = false) => {
    ui("status").textContent = message;
    ui("status").dataset.error = error;
  };
  const error = e => status(e.message, true);
  function button(name, title, run) {
    const b = element("button", "", name);
    b.type = "button";
    b.title = title;
    b.onclick = run;
    return b;
  }
  function lock(active) {
    pending = active;
    ui("layout").inert = active;
    if (active && project && !project.directory && !project.remote) status("Review the request in the Windows approval dialog.");
  }
  async function operation(run) {
    if (pending || terminal) return status("Finish the current action first.", true);
    lock(true);
    try { await run(); } catch (e) { error(e); }
    finally { lock(false); }
  }
  function toggle(name, target, show) {
    ui(target).hidden = !show;
    ui(name).setAttribute("aria-pressed", String(show));
  }
  function files(show) {
    toggle("files", "sidebar", show);
    if (show && narrow()) preview(false);
  }
  function list() {
    const filter = ui("filter").value.toLowerCase();
    const rows = new Set([...items, ...Array.from(tabs.keys()).filter(path => path.startsWith(directory)
      && !path.slice(directory.length).includes("/")).map(path => path.slice(directory.length))]);
    const out = document.createDocumentFragment();
    for (const name of rows) {
      if (!name.toLowerCase().includes(filter)) continue;
      const path = directory + name, folder = name.endsWith("/");
      const b = button("", path, () => folder ? browse(path) : openFile(path));
      const tag = folder ? "▸" : /\.html?$/.test(name) ? "<>" : /\.css$/.test(name) ? "#" : "·";
      b.append(element("span", "ed-symbol", tag), element("span", "ed-name", name.replace(/\/$/, "")));
      if (changed.has(path)) b.append(element("small", "ed-change", "Edited"));
      b.setAttribute("aria-current", String(path === current?.path));
      out.append(b);
    }
    if (!out.childNodes.length) out.append(element("small", "", filter ? "No matching files" : "No eligible files here"));
    ui("list").replaceChildren(out);
    ui("up").hidden = !directory;
    ui("up").textContent = "↑  " + directory;
    ui("up").title = "Up one folder";
  }
  async function browse(path) {
    await operation(async () => {
      const data = await native({ action:"list", path:path.slice(0,-1) });
      items = data.items;
      for (const name of data.changed || []) changed.add(path + name);
      directory = path;
      ui("filter").value = "";
      ui("create").hidden = true;
      if (!ui("command").length) ui("command").replaceChildren(...data.commands.map(c => new Option(c)));
      list();
      status("Only eligible project text files up to 128 KiB are shown.");
    });
  }
  function renderTabs() {
    ui("tabs").replaceChildren();
    for (const file of tabs.values()) {
      const group = element("div");
      const tab = button((modified(file) ? "● " : "") + label(file), file.path, () => select(file));
      tab.setAttribute("aria-current", String(file === current));
      const close = button("×", "Close " + label(file), () => discard([file], () => {
        tabs.delete(file.path);
        if (!project) items = items.filter(name => name !== file.path);
        select(file === current ? Array.from(tabs.values()).at(-1) : current);
      }));
      close.setAttribute("aria-label", close.title);
      group.append(tab, close);
      ui("tabs").append(group);
    }
    ui("tabs").querySelector("[aria-current=true]")?.scrollIntoView({block:"nearest", inline:"nearest"});
    ui("save").disabled = ui("revert").disabled = !current || !modified(current);
  }
  function position() {
    const prefix = text.value.slice(0, text.selectionStart);
    ui("position").textContent = "Ln " + prefix.split("\n").length + ", Col " + (prefix.length - prefix.lastIndexOf("\n"));
  }
  // Render text nodes, never source as HTML. Keep native textarea editing, selection and undo.
  function paint() {
    const colors = ui("colors");
    colors.replaceChildren();
    const source = text.value;
    const filename = current?.path || "";
    const enabled = source.length <= 64000 && /\.(?:[cm]?[jt]sx?|py|rb|c|cc|cpp|cs|h|java|rs|json|css|html|xml|go|sh|yaml|yml|toml|sql)$/i.test(filename);
    ui("canvas").classList.toggle("ed-colored",enabled);
    if (!enabled) return;
    const pattern = /<!--[\s\S]*?-->|\/\*[\s\S]*?\*\/|\/\/[^\n]*|#[^\n]*|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|<\/?[\w-]+|[<>]|\b(?:const|let|var|function|class|from|import|export|return|def|async|await|for|in|of|if|elif|else|try|catch|except|finally|throw|switch|case|break|while|public|private|new|void|int|str|bool|true|false|null|True|False|None|type|interface|struct|fn|func|package|yield|super|this|self|with|as|use|enum|static|print|continue|match|assert|\d+(?:\.\d+)?)\b/g;
    const nodes = document.createDocumentFragment();
    let offset = 0;
    for (const match of source.matchAll(pattern)) {
      const token = match[0];
      const style = /^(?:\/|#|<!--)/.test(token) ? "comment" : /^["']/.test(token) ? "string" :
        /^[<>]/.test(token) ? "tag" : /^\d/.test(token) ? "number" : "key";
      nodes.append(source.slice(offset,match.index), element("span","ed-" + style,token));
      offset = match.index + token.length;
    }
    colors.append(nodes,source.slice(offset) + "\n");
    syncScroll();
  }
  function syncScroll() {
    ui("lines").scrollTop = text.scrollTop;
    ui("colors").scrollTop = text.scrollTop;
    ui("colors").scrollLeft = text.scrollLeft;
  }
  function find(backward) {
    const query = ui("query").value;
    if (!query) return;
    const at = backward ? (text.selectionStart ? text.value.lastIndexOf(query,text.selectionStart - 1) : -1)
      : text.value.indexOf(query,text.selectionEnd);
    const start = at < 0 ? (backward ? text.value.lastIndexOf(query) : text.value.indexOf(query)) : at;
    if (start < 0) return status("No matches in this file.");
    reveal(start,query.length);
  }
  function reveal(start, length) {
    text.focus();
    text.setSelectionRange(start,start + length);
    const row = text.value.slice(0,start).split("\n");
    text.scrollTop = (row.length - 1)*22 - text.clientHeight / 2;
    text.scrollLeft = (row.at(-1).length * 8.4) - text.clientWidth / 2;
    position();
    status((length ? "Match on line " : "Line ") + row.length + ".");

  }
  ui("find").onsubmit = event => { event.preventDefault(); find(false); };
  ui("previous").onclick = () => find(true);
  ui("find-close").onclick = () => { ui("find").hidden = true; text.focus(); };
  function startSearch() {
    changes(false);
    ui("find").hidden = false;
    if (text.selectionEnd > text.selectionStart) ui("query").value = text.value.slice(text.selectionStart,text.selectionEnd);
    ui("query").focus();
    ui("query").select();
  }
  ui("search").onclick = startSearch;
  const jump = ui("jump"), term = ui("term"), hits = ui("hits");
  function searchTabs() {
    const paths = ui("path-mode").getAttribute("aria-pressed") === "true";
    const exact = ui("case").getAttribute("aria-pressed") === "true";
    const line = paths && term.value.match(/:(\d+)$/);
    const value = line ? term.value.slice(0,line.index) : term.value;
    hits.replaceChildren();
    if (!paths && !value) {
      ui("summary").textContent = "Search unsaved and saved text in open tabs only.";
      return;
    }
    const pattern = new RegExp(value.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"), exact ? "gu" : "giu");
    const results = document.createDocumentFragment();
    let count = 0, filesFound = 0;
    for (const file of tabs.values()) {
      if (line && !value && file !== current) continue;
      const source = file.value;
      let number = 1, offset = 0, first = true;
      for (const match of (paths ? file.path : source).matchAll(pattern)) {
        if (count === 100) break;
        if (paths && line) {
          while (number < Number(line[1])) {
            const next = source.indexOf("\n",offset);
            if (next < 0) break;
            offset = next + 1;
            number++;
          }
          if (number !== Number(line[1])) break;
        } else if (!paths) {
          number += source.slice(offset,match.index).split("\n").length - 1;
          offset = match.index;
        }
        if (first) {
          first = false;
          filesFound++;
          results.append(element("strong","",file.path + (modified(file) ? " •" : "")));
        }
        const at = offset, size = paths ? 0 : match[0].length;
        const row = button("", file.path + ":" + number, () => {
          jump.close();
          if (current !== file) select(file);
          if (narrow()) { files(false); preview(false); }
          ui("find").hidden = true;
          changes(false);
          reveal(at,size);
        });
        const snippet = element("span","");
        snippet.append(source.slice(Math.max(0,at-28),at).split("\n").pop(),
          element("mark","",source.slice(at,at+size)),source.slice(at+size,at+size+100).split("\n")[0]);
        row.append(element("small","",String(number)), snippet);
        results.append(row);
        count++;
        if (paths) break;
      }
      if (count === 100) break;
    }
    hits.append(results);
    hits.scrollTop = 0;
    ui("summary").textContent = !count ? "No matches in open tabs." :
      (count === 100 ? "First 100 results" : count + (count === 1 ? " result" : " results")) +
      " in " + filesFound + (filesFound === 1 ? " tab" : " tabs");
  }
  function openSearch(paths, value = "") {
    ui("path-mode").setAttribute("aria-pressed",String(paths));
    ui("content-mode").setAttribute("aria-pressed",String(!paths));
    term.placeholder = paths ? "File name, file:line or :line" : "Find text in open tabs";
    term.value = value;
    searchTabs();
    if (!jump.open) jump.showModal();
    term.focus();
    if (value === ":") term.setSelectionRange(1,1);
    else term.select();
  }
  ui("jump-open").onclick = () => openSearch(true);
  ui("everywhere").onclick = () => openSearch(false,ui("query").value);
  ui("content-mode").onclick = () => openSearch(false);
  ui("path-mode").onclick = () => openSearch(true);
  ui("case").onclick = () => {
    ui("case").setAttribute("aria-pressed",String(ui("case").getAttribute("aria-pressed") !== "true"));
    searchTabs();
    term.focus();
  };
  ui("jump-close").onclick = () => jump.close();
  jump.onclose = () => { term.value = ""; hits.replaceChildren(); ui("summary").textContent = ""; };
  term.oninput = searchTabs;
  jump.onkeydown = event => {
    if (event.target !== term && !hits.contains(event.target)) return;
    if (event.key === "Enter" && event.target === term) {
      event.preventDefault();
      hits.querySelector("button")?.click();
    } else if (["ArrowDown","ArrowUp"].includes(event.key)) {
      event.preventDefault();
      const rows = [term,...hits.querySelectorAll("button")];
      rows[(rows.indexOf(event.target) + (event.key === "ArrowDown" ? 1 : -1) + rows.length) % rows.length].focus();
    }
  };
  function lines() {
    paint();
    const count = text.value.split("\n").length;
    if (+ui("lines").dataset.count !== count) {
      ui("lines").textContent = Array.from({length:count}, (_,i) => i+1).join("\n");
      ui("lines").dataset.count = count;
    }
    position();
  }
  function select(file) {
    if (current) Object.assign(current, {cursor:text.selectionStart, top:text.scrollTop});
    current = file;
    ui("find").hidden = true;
    ui("query").value = "";
    ui("colors").replaceChildren();
    ui("empty").hidden = !!file;
    ui("document").hidden = !file;
    text.value = file?.value || "";
    ui("path").textContent = file?.path || "";
    ui("path").title = ui("path").textContent;
    if (file) {
      tabs.set(file.path, file);
      if (narrow()) { files(false); preview(false); }
      changes(false);
      lines();
      text.setSelectionRange(file.cursor || 0, file.cursor || 0);
      text.scrollTop = file.top || 0;
      ui("lines").scrollTop = text.scrollTop;
    } else if (narrow()) files(true);
    list();
    renderTabs();
    if (!address) updatePreview();
  }
  async function openFile(path) {
    if (tabs.has(path)) return select(tabs.get(path));
    await operation(async () => {
      const data = await native({action:"read", path});
      const value = data.text.replace(/\r\n?/g,"\n");
      select({path, value, original:value, previous:data.previous?.replace(/\r\n?/g,"\n"), revision:data.revision});
      if (data.previous != null && !project.remote) changes(true);
      status(project.remote ? "Ctrl+S to stage in this tab" : "Editing locally · Ctrl+S to review and save");
    });
    if (current?.path === path && !ui("source").hidden) text.focus();
  }
  function download() {
    const link = document.createElement("a");
    link.download = label(current);
    link.href = URL.createObjectURL(new Blob([current.value], {type:"text/plain;charset=utf-8"}));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    status("Download requested. Check the copy before closing your draft.");
  }
  async function save() {
    if (!current || pending) return;
    if (!project || (project.directory && !window.showSaveFilePicker)) return download();
    if (!modified(current)) return;
    const file = current;
    await operation(async () => {
      const data = await native({action:"save", path:file.path, text:file.value, revision:file.revision});
      Object.assign(file, {revision:data.revision, original:file.value, draft:false, previous:undefined});
      changed.delete(file.path);
      list();
      if (file.path === directory + label(file) && !items.includes(label(file))) items.push(label(file));
      renderTabs();
      changes(false);
      status((project.remote ? "Staged in this tab: " : "Saved ") + file.path);
    });
  }
  function discard(rows, done) {
    if (terminal || pending) return status("Wait for the action to finish or stop the command first.", true);
    const dirty = rows.filter(modified);
    if (!dirty.length) return done();
    ui("question").textContent = "Discard unsaved changes to " + dirty.map(label).join(", ") + "?";
    ui("confirm").showModal();
    ui("keep").onclick = () => ui("confirm").close();
    ui("discard").onclick = () => { ui("confirm").close(); done(); };
  }

  function changes(show) {
    ui("changes").setAttribute("aria-pressed", String(show));
    ui("code").setAttribute("aria-pressed", String(!show));
    if (show) ui("find").hidden = true;
    ui("source").hidden = show;
    ui("diff").hidden = !show;
    const pane = ui("diff");
    pane.replaceChildren();
    if (!show) { syncScroll(); return; }
    const agent = !modified(current) && current.previous != null;
    if (!modified(current) && !agent) { pane.textContent = "No unsaved changes."; return; }
    const before = agent ? current.previous : current.original;
    renderProjectDiff(pane,before,current.value,agent ? (project?.remote ? "GitHub" : "before agent edits")
      : project?.remote ? "last staged text" : project ? "disk at last open or save" : "the original");
  }

  function preview(show) {
    toggle("preview","browser",show);
    if (show && narrow()) files(false);
    if (!show) { ui("frame").replaceChildren(); address = ""; ui("url").value = ""; }
    else updatePreview();
  }
  function updatePreview() {
    clearTimeout(previewTimer);
    if (ui("browser").hidden) return;
    const frame = element("iframe");
    frame.title = "Page preview";
    frame.referrerPolicy = "no-referrer";
    const note = ui("preview-note");
    if (address) {
      frame.setAttribute("sandbox","allow-scripts");
      frame.src = address;
      note.textContent = "Local site · Scripts enabled. Some apps block embedded previews.";
    } else {
      frame.setAttribute("sandbox","");
      let markup = "";
      if (!current) note.textContent = "Open an HTML or Markdown file to preview it.";
      else if (/\.html?$/i.test(current.path)) {
        // Parse in an inert template. Only static HTML and styles reach the sandbox.
        const page = document.createElement("template");
        page.innerHTML = current.value;
        for (const link of page.content.querySelectorAll('link[rel="stylesheet"]')) {
          const style = tabs.get(current.path.slice(0,current.path.lastIndexOf("/")+1) +
            (link.getAttribute("href") || "").replace(/^\.\//, ""));
          if (style && /\.css$/i.test(style.path) && !/<\/style/i.test(style.value))
            link.replaceWith(element("style","",style.value));
        }
        page.content.querySelectorAll("base,meta,link,script,iframe,frame,object,embed,form[action],template,noscript").forEach(node => node.remove());
        page.content.querySelectorAll("[href]").forEach(node => node.removeAttribute("href"));
        markup = page.innerHTML;
        note.textContent = "Static HTML · Open linked CSS files to include them. Scripts are off.";
      } else if (/\.md$/i.test(current.path)) {
        const article = element("article");
        renderAssistantMarkdown(article, current.value);
        article.querySelectorAll("[href]").forEach(node => node.removeAttribute("href"));
        markup = "<style>body{font:16px/1.6 system-ui;margin:24px;overflow-wrap:anywhere}pre{white-space:pre-wrap}</style>" + article.innerHTML;
        note.textContent = "Markdown preview";
      } else {
        markup = element("pre", "", current.value).outerHTML;
        note.textContent = "Plain text · Choose an HTML or Markdown file for a formatted preview.";
      }
      frame.srcdoc = '<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:; base-uri \'none\'; form-action \'none\'">' + markup;
    }
    ui("frame").replaceChildren(frame);
  }
  ui("navigate").onsubmit = event => {
    event.preventDefault();
    const value = ui("url").value.trim();
    if (!project || project.remote || project.directory || !value) return;
    try {
      const url = new URL(/^https?:\/\//i.test(value) ? value : "http://" + value);
      if (!["localhost","127.0.0.1"].includes(url.hostname) || !["http:","https:"].includes(url.protocol)
          || url.username || url.password || !url.port || url.port === location.port) throw Error();
      ui("url").value = address = url.href;
      updatePreview();
      status("Showing the local development server.");
    } catch { status("Use a running local site with its own port, for example localhost:3000.", true); }
  };
  ui("current").onclick = () => { address = ui("url").value = ""; updatePreview(); };
  ui("refresh").onclick = updatePreview;
  ui("run").onsubmit = async event => {
    event.preventDefault();
    if (!project || project.remote || project.directory || pending || terminal) return;
    const command = ui("command").value;
    if (!command) return status("Refresh the folder before running a command.", true);
    const log = ui("output");
    const prefix = log.textContent.slice(-65536) + "\n$ " + command + "\n";
    terminal = new AbortController();
    ui("submit").disabled = ui("clear").disabled = true;
    ui("exit").textContent = "Waiting for approval";
    log.textContent = prefix;
    status("Runs with your Windows permissions. Review the command before allowing it.");
    function display(data) {
      ui("stop").hidden = false;
      ui("exit").textContent = "Running";
      if (data.exit != null) log.textContent = prefix + data.output;
      else log.append(data.output);
      log.scrollTop = log.scrollHeight;
    }
    try {
      const result = await folderRequest({editor:project.id, command}, display, terminal.signal);
      display(result);
      ui("exit").textContent = "Exit " + result.exit;
      log.textContent += "\n" + (result.truncated ? "Output limited to 64 KiB. " : "") + "Exit " + result.exit + "\n";
      status("Command finished. Reopen files to see external changes.");
    } catch (e) {
      ui("exit").textContent = "Stopped";
      const message = e.name === "AbortError" ? "Command stopped." : e.message;
      log.textContent += "\n" + message + "\n";
      status(message, true);
    } finally {
      log.scrollTop = log.scrollHeight;
      terminal = null;
      ui("stop").hidden = true;
      ui("submit").disabled = ui("clear").disabled = false;
    }
  };
  ui("stop").onclick = () => terminal?.abort();
  ui("clear").onclick = () => { ui("output").textContent = ui("exit").textContent = ""; };
  ui("terminal").onclick = () => {
    if (!ui("console").hidden && terminal) return ui("stop").focus();
    toggle("terminal", "console", ui("console").hidden);
    if (!ui("console").hidden) { files(!narrow() && !ui("sidebar").hidden); ui("command").focus(); }
  };
  ui("files").onclick = () => files(ui("sidebar").hidden);
  ui("preview").onclick = () => preview(ui("browser").hidden);
  ui("filter").oninput = list;
  ui("reload").onclick = () => browse(directory);
  ui("up").onclick = () => browse(directory.split("/").slice(0,-2).join("/") + (directory.split("/").length > 2 ? "/" : ""));
  ui("new").onclick = ui("start").onclick = () => {
    files(true);
    ui("create").hidden = false;
    ui("create").copySource = "";
    ui("name").value = "";
    ui("name").focus();
  };
  ui("cancel").onclick = () => { ui("create").hidden = true; };
  ui("create").onsubmit = event => {
    event.preventDefault();
    const name = ui("name").value.trim(), path = directory + name;
    if (!/^[\w@+() -][\w@+(). -]*$/.test(name) || name.endsWith("."))
      return status("Enter a filename in the current folder, such as index.html.", true);
    if (tabs.has(path) || items.includes(name)) return status("This file already exists.", true);
    ui("create").hidden = true;
    ui("filter").value = "";
    select({path, value:ui("create").copySource, original:"", draft:true, revision:null});
    status(project?.remote ? "New draft · Save to stage in this tab." : project ? "New draft · Save to create it on disk." : "New draft · Download to keep a copy.");
    text.focus();
  };
  ui("open").onclick = () => ui("input").click();
  ui("input").onchange = async event => {
    const picked = [...event.target.files];
    event.target.value = "";
    let skipped = 0;
    if (pending) return;
    lock(true);
    try {
      for (const file of picked) {
        if (file.size > 131072 || tabs.has(file.name) || tabs.size >= 40) { skipped++; continue; }
        try {
          const value = new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer()).replace(/\r\n?/g,"\n");
          if (value.includes("\0")) { skipped++; continue; }
          select({path:file.name, value, original:value});
        } catch { skipped++; }
      }
      status(skipped ? "Some files skipped. Choose distinct UTF-8 text files up to 128 KiB, 40 at a time." :
        "Local copies · Download to keep your edits.", !!skipped);
    } finally { lock(false); }
  };
  ui("save").onclick = save;
  ui("download").onclick = () => {
    if (!project || project.directory || project.remote) return download();
    ui("new").click();
    ui("name").value = label(current);
    ui("create").copySource = current.value;
    ui("name").select();
    status("Choose a new name to copy this draft into the current folder.");
  };
  ui("revert").onclick = () => discard([current], () => {
    current.value = current.original;
    select(current);
    status("Edits reverted.");
  });
  ui("code").onclick = () => { changes(false); text.focus(); };
  ui("changes").onclick = () => changes(true);
  text.onscroll = syncScroll;
  text.onselect = text.onkeyup = text.onclick = position;
  text.oninput = () => {
    const wasModified = modified(current);
    current.value = text.value;
    if (wasModified !== modified(current)) renderTabs();
    lines();
    if (!address && !ui("browser").hidden) {
      clearTimeout(previewTimer);
      previewTimer = setTimeout(updatePreview,250);
    }
  };
  dialog.addEventListener("keydown", event => {
    if (ui("confirm").open || jump.open || pending) return;
    if (current && (event.ctrlKey || event.metaKey)) {
      const key = event.key.toLowerCase();
      if (key === "p" || key === "g" || (key === "f" && event.shiftKey)) {
        event.preventDefault();
        const selected = text.value.slice(text.selectionStart,text.selectionEnd);
        openSearch(key !== "f", key === "g" ? ":" : key === "f" && !selected.includes("\n") ? selected : "");
        return;
      }
    }
    if (event.key === "Escape" && !ui("find").hidden) {
      event.preventDefault();
      ui("find-close").click();
    }
    if (current && (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "f") {
      event.preventDefault();
      startSearch();
    }
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      if (current) save();
    }
  });
  function close() {
    discard(Array.from(tabs.values()), () => {
      preview(false);
      changed.clear();
      tabs.clear();
      items = [];
      current = project = null;
      ui("colors").replaceChildren();
      ui("create").copySource = "";
      ui("query").value = "";
      text.value = ui("output").textContent = ui("exit").textContent = ui("name").value = "";
      for (const id of ["diff","list","tabs","command","root","path","up","status"]) ui(id).replaceChildren();
      dialog.close();
      form.elements.goal.focus();
    });
  }
  dialog.addEventListener("cancel", event => { event.preventDefault(); close(); });
  ui("back").onclick = ui("close").onclick = close;
  window.addEventListener("beforeunload", event => {
    if (dialog.open && (terminal || Array.from(tabs.values()).some(modified))) {
      event.preventDefault();
      event.returnValue = true;
    }
  });
  async function openEditor(options = {}) {
    documentUI("composer-tools").open = false;
    if (busy) return showNotice("Finish the current task first.");
    if (!projectFolder && !documentUI("choose-project").hidden) {
      await chooseProject();
      if (!projectFolder) return;
    }
    project = options.github ? options.github : options.directory ? {name:options.directory.name,directory:options.directory} : projectFolder;
    directory = "";
    ui("filter").value = "";
    ui("download").textContent = project ? "Save copy" : "Download";
    ui("root").textContent = project?.name || "Project editor";
    ui("privacy").textContent = project ? "Local files · Nothing is shared with a model." : "These files stay in your browser tab. Download your edits before closing.";
    ui("hint").textContent = project ? "Choose a file in the explorer, or create one in this folder." :
      "Open text files from your computer or create a new draft. Install HALO for Windows for project folders and the terminal.";
    ui("create").hidden = true;
    ui("terminal").hidden = ui("save").hidden = ui("reload").hidden = ui("url").hidden = ui("go").hidden = !project;
    if (project?.directory) {
      ui("terminal").hidden = ui("url").hidden = ui("go").hidden = true;
      ui("privacy").textContent = "Local folder · Save opens a file picker. Choose the exact file in this folder.";
      ui("download").textContent = "Download";
      ui("save").hidden = !window.showSaveFilePicker;
    }
    if (project?.remote) {
      ui("terminal").hidden = ui("url").hidden = ui("go").hidden = true;
      ui("download").textContent = "Download";
      ui("privacy").textContent = "GitHub · Save stages changes in this tab. Close the editor to review and publish.";
    }
    ui("open").hidden = !!project;
    ui("output").textContent = "Windows asks before running each command.";
    toggle("terminal","console",false);
    files(true);
    select(null);
    status("Local editor · Ctrl+S to download");
    dialog.showModal();
    if (project) await browse("");
    if (options.newFile && dialog.open) ui("new").click();
  }
  documentUI("open-editor").addEventListener("projectopen",event => openEditor(event.detail));
  documentUI("project-edit").onclick = documentUI("open-editor").onclick = openEditor;
})();
