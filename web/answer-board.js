// Board membership references existing runs. Never duplicate chat text in storage.
window.answerBoard = (() => {
  const dialog = document.getElementById("answer-board");
  const get = id => document.getElementById("board-" + id);
  const key = "halo.answer-board.v1";
  const rulesKey = "halo.answer-checks.v1";
  const panels = {add:"picker", check:"rules", compose:"draft"};
  const labels = {has:"Includes", lacks:"Excludes", limit:"Max words"};
  let ids = [], preferred = null, blind = false;
  let checks = [], selectionOrder = [];
  const draftSources = new Set();
  const reviewOrders = new Map();
  const status = message => { get("status").textContent = message; };
  const draft = get("text");
  const words = text => text.match(/\S+/gu)?.length || 0;
  const name = run => answerModel(run) || run.primary_label || policyName(run.policy) || "Unknown model";
  const eligible = () => runs.filter(run => run?.id && typeof run.result === "string" && run.result.trim());
  const current = () => ids.map(id => eligible().find(run => run.id === id)).filter(Boolean);

  function save() {
    try {
      localStorage.setItem(key, JSON.stringify({ids,preferred}));
    } catch { status("Board changes will only last in this tab."); }
  }
  function load() {
    try {
      const saved = JSON.parse(localStorage.getItem(key) || "{}");
      ids = Array.isArray(saved.ids) ? [...new Set(saved.ids)].slice(0,4) : [];
      ids = current().map(run => run.id);
      preferred = ids.includes(saved.preferred) ? saved.preferred : null;
    } catch { ids = []; preferred = null; }
  }
  function button(text, action, style = "chip-button") {
    const node = element("button",style,text);
    node.type = "button";
    node.onclick = action;
    return node;
  }
  function panel(active) {
    for (const [trigger,id] of Object.entries(panels)) {
      get(id).hidden = active !== trigger;
      get(trigger).setAttribute("aria-expanded", String(active === trigger));
    }
    if (active === "add") {
      get("search").value = "";
      get("project").replaceChildren(new Option("All projects",""),
        ...chatProjects.map(p => new Option(p.name,p.id)));
      search();
      get("search").focus();
    }
  }
  function search() {
    const q = get("search").value.trim().toLowerCase();
    const project = chatProjects.find(p => p.id === get("project").value);
    const list = get("results");
    list.replaceChildren();
    for (const run of eligible()) {
      const chat = run.conversation_id ? "chat:"+run.conversation_id : "run:"+run.id;
      if (ids.includes(run.id) || (project && !project.chats.includes(chat))) continue;
      if (![run.goal,run.result,name(run)].some(value => String(value).toLowerCase().includes(q))) continue;
      const row = button("", () => {
        ids.push(run.id);
        if (selectionOrder.length) selectionOrder.push(run.id);
        panel(null);
        status("");
        render();
        save();
      }, "board-result");
      row.append(element("strong","",run.goal || "Untitled"), element("small","",name(run)+" · "+run.result.slice(0,140)));
      list.append(row);
    }
    if (!list.childElementCount) list.append(element("p","","No other matching answers. Send a prompt in a regular chat to add more."));
  }

  function matches(text, rule) {
    if (rule.kind === "limit") return words(text) <= Number(rule.value);
    return text.toLowerCase().includes(rule.value.toLowerCase()) === (rule.kind === "has");
  }
  const describe = rule => labels[rule.kind]+" · "+rule.value;
  function countDraft() {
    const passed = checks.filter(rule => matches(draft.value,rule)).length;
    get("count").textContent = words(draft.value)+" words"+(checks.length ? " · "+passed+"/"+checks.length+" checks" : "");
    get("copy").disabled = get("insert").disabled = !draft.value.trim();
  }
  function insert(text) {
    if (busy || privateChat) return status("Finish this run and return to regular chat first.");
    appendToDraft(text, status, "The composer would exceed its limit. Shorten your draft first.", () => {
      dialog.close();
      navigate("workbench");
    });
  }
  function card(run, index, baseline) {
    const article = element("article","board-card");
    article.dataset.id = run.id;
    const label = "Answer "+String.fromCharCode(65+index);
    article.setAttribute("aria-label",label);
    const head = element("div","board-row");
    const remove = button("×", () => {
      ids = ids.filter(id => id !== run.id);
      selectionOrder = selectionOrder.filter(id => id !== run.id);
      if (preferred === run.id) preferred = null;
      render();
      save();
      if (!ids.length) panel("add");
    }, "close-button");
    remove.setAttribute("aria-label","Remove "+label);
    remove.disabled = blind;
    head.append(element("strong","",label),remove);
    const title = element("details","board-prompt");
    title.append(element("summary","",run.goal || "Untitled"),element("p","",run.goal || ""));
    const metric = run.metrics;
    const details = [words(run.result)+" words"];
    if (run.status === "partial") details.unshift("Partial");
    if (!blind && metric) {
      if (Number.isFinite(metric.latency_ms)) details.push(time(metric.latency_ms));
      if (Number.isFinite(metric.cloud_cost_usd)) details.push(cost(metric.cloud_cost_usd)+" est.");
    }
    const content = element("div","assistant-content board-answer");
    content.tabIndex = 0;
    renderAssistantMarkdown(content,run.result);
    const score = element("div","board-score");
    const failed = checks.filter(rule => !matches(run.result,rule));
    if (checks.length) {
      const summary = element("details","");
      summary.append(element("summary","",(checks.length-failed.length)+"/"+checks.length+" checks passed"));
      for (const rule of checks) summary.append(element("div","",(failed.includes(rule) ? "✗ " : "✓ ")+describe(rule)));
      score.append(summary);
      if (baseline && baseline !== run) {
        const changes = checks.filter(rule => matches(baseline.result,rule) !== matches(run.result,rule));
        const lost = changes.filter(rule => failed.includes(rule));
        const gained = changes.length-lost.length;
        const diff = element("div","board-diff", changes.length ? gained+" gained · "+lost.length+" lost" : "Same checks passed");
        for (const rule of changes) summary.append(element("div","",(lost.includes(rule) ? "Lost · " : "Gained · ")+describe(rule)));
        score.prepend(diff);
      } else if (baseline) score.prepend(element("div","board-diff","Selected baseline"));
    }
    const tools = element("div","board-row");
    const pick = button(preferred === run.id ? "Selected" : "Choose", () => {
      preferred = preferred === run.id ? null : run.id;
      render();
      save();
      status(preferred ? label+" selected"+(blind ? ". Reveal models to see its source." : ".") : "");
    });
    pick.setAttribute("aria-pressed",String(preferred === run.id));
    article.classList.toggle("board-chosen",preferred === run.id);
    const add = button("Add to draft", () => {
      const selection = window.getSelection();
      const excerpt = selection?.rangeCount && content.contains(selection.anchorNode) && content.contains(selection.focusNode)
        ? selection.toString().trim() : "";
      draftSources.add(run.id);
      draft.value += (draft.value ? "\n\n" : "")+(excerpt || run.result);
      panel("compose");
      countDraft();
      draft.scrollTop = draft.scrollHeight;
      status(excerpt ? "Added selected passage." : "Added full answer.");
    });
    add.title = "Add selected text or this entire answer";
    add.onmousedown = event => event.preventDefault();
    tools.append(pick,add);
    if (!blind && run.goal) {
      const refine = button(failed.length ? "Fix gaps" : "Try again", () => {
        const requirements = checks.map(rule => "- "+describe(rule)).join("\n");
        const prompt = run.goal + (requirements ? "\n\nResponse requirements\n"+requirements : "");
        insert(prompt);
      },"text-button");
      refine.title = "Put the original question and current checks in the composer for review";
      tools.append(refine);
    }
    article.append(head);
    if (!blind) article.append(element("strong","board-source",name(run)));
    article.append(element("small","",details.join(" · ")),title,score,content,tools);
    return article;
  }

  // Harness² selection pattern: review anonymized candidates, then reveal the mapping.
  function shuffle() {
    const group = JSON.stringify([...ids].sort());
    if (!reviewOrders.has(group)) {
      const order = [...ids];
      for (let i = order.length-1; i > 0; i--) {
        const j = Math.floor(Math.random()*(i+1));
        [order[i],order[j]] = [order[j],order[i]];
      }
      reviewOrders.set(group,order);
    }
    selectionOrder = [...reviewOrders.get(group)];
    preferred = null;
    blind = true;
  }
  function render() {
    const rows = current();
    if (selectionOrder.length) rows.sort((a,b) => selectionOrder.indexOf(a.id)-selectionOrder.indexOf(b.id));
    const cards = get("cards");
    const baseline = rows.find(row => row.id === preferred);
    const scroll = new Map([...cards.children].map(node => [node.dataset.id,node.querySelector(".board-answer")?.scrollTop]));
    cards.replaceChildren(...rows.map((row,i) => card(row,i,baseline)));
    for (const node of cards.children) node.querySelector(".board-answer").scrollTop = scroll.get(node.dataset.id) || 0;
    if (!rows.length) cards.append(element("p","board-empty","Choose up to four saved replies to compare side by side."));
    get("add").disabled = blind || rows.length >= 4;
    get("blind").disabled = rows.length < 2;
    get("blind").setAttribute("aria-pressed",String(blind));
    get("blind").textContent = blind ? "Reveal models" : "Blind review";
    get("check").textContent = checks.length ? "Checks · "+checks.length : "Checks";
    get("chips").replaceChildren(...checks.map(rule => button(describe(rule)+" ×", () => {
      checks = checks.filter(item => item !== rule);
      render();
    })));
    get("remember").disabled = !checks.length;
    get("restore").hidden = get("forget").hidden = !savedChecks().length;
    get("value").disabled = checks.length >= 8;
    get("rule-form").querySelector("button").disabled = checks.length >= 8;
    countDraft();
  }
  function reset() {
    ids = []; preferred = null; blind = false; selectionOrder = []; checks = [];
    draft.value = get("value").value = get("search").value = "";
    draftSources.clear();
    reviewOrders.clear();
    try { localStorage.removeItem(key); } catch {}
    get("results").replaceChildren();
    get("cards").replaceChildren();
    dialog.close();
  }
  function open(incoming = [], compare = false) {
    if (privateChat || dialog.open) return;
    load();
    const available = eligible().map(run => run.id);
    const add = incoming.filter(id => available.includes(id) && !ids.includes(id));
    if (compare) {
      if (ids.some(id => !incoming.includes(id)) && !confirm("Replace the current cards with the comparison results? Your draft and saved chats will stay.")) return;
      ids = incoming.filter(id => available.includes(id)).slice(0,4);
      preferred = null;
    } else if (ids.length + add.length <= 4) ids.push(...add);
    blind = false;
    selectionOrder = [];
    status(incoming.some(id => !ids.includes(id)) ? "Answer unavailable or board full. Remove a card to make space." : "");
    if (compare && ids.length >= 2) shuffle();
    save();
    render();
    dialog.showModal();
    panel(ids.length ? null : "add");
  }
  for (const [trigger,id] of Object.entries(panels)) {
    get(trigger).onclick = () => panel(get(id).hidden ? trigger : null);
  }
  get("blind").onclick = () => {
    panel(null);
    if (blind) blind = false;
    else shuffle();
    render();
    status(blind ? "Model names and costs are hidden. Choose an answer, then reveal the models." : "");
  };
  get("kind").onchange = () => {
    const limit = get("kind").value === "limit";
    get("value").placeholder = limit ? "Word count" : get("kind").value === "has" ? "Required phrase" : "Phrase to avoid";
    get("value").inputMode = limit ? "numeric" : "text";
  };
  get("rule-form").onsubmit = event => {
    event.preventDefault();
    const kind = get("kind").value, value = get("value").value.trim();
    if (!value || checks.length >= 8) return;
    if (kind === "limit" && !/^[1-9]\d{0,5}$/.test(value)) return status("Enter a positive whole number up to 999999.");
    if (checks.some(rule => rule.kind === kind && rule.value.toLowerCase() === value.toLowerCase())) return status("That check already exists.");
    checks.push({kind,value});
    get("value").value = "";
    status("");
    render();
  };
  get("search").oninput = get("project").onchange = search;
  get("open").onclick = () => open();
  get("close").onclick = () => dialog.close();
  get("clear").onclick = () => {
    if (confirm("Clear the board, checks and combined draft? Saved chats will stay in history.")) reset();
  };
  draft.oninput = countDraft;
  get("insert").onclick = () => insert(draft.value);
  get("copy").onclick = async () => {
    try { await navigator.clipboard.writeText(draft.value); status("Copied draft."); }
    catch { status("Select the draft and copy it manually."); }
  };
  dialog.onclose = () => {
    get("cards").replaceChildren();
    get("results").replaceChildren();
  };
  function forget(removed) {
    reviewOrders.clear();
    load();
    if (removed.some(id => draftSources.has(id))) {
      draft.value = "";
      draftSources.clear();
    }
    ids = ids.filter(id => !removed.includes(id));
    if (!ids.includes(preferred)) preferred = null;
    save();
  }
  function savedChecks() {
    try {
      const data = JSON.parse(localStorage.getItem(rulesKey));
      if (Array.isArray(data) && data.length <= 8 && data.every(rule =>
        Object.hasOwn(labels,rule.kind) && typeof rule.value === "string" &&
        rule.value.length <= 100 && rule.value.trim() &&
        (rule.kind !== "limit" || /^[1-9]\d{0,5}$/.test(rule.value)))) return data;
    } catch {}
    return [];
  }
  get("remember").onclick = () => {
    if (savedChecks().length && !confirm("Replace your previously saved checks on this device?")) return;
    try {
      localStorage.setItem(rulesKey, JSON.stringify(checks));
      status("Saved these checks in this profile.");
      render();
    } catch { status("Could not save checks on this device."); }
  };
  get("restore").onclick = () => {
    if (checks.length && !confirm("Replace the current checks with your saved checks?")) return;
    checks = savedChecks();
    status("Loaded saved checks.");
    render();
  };
  get("forget").onclick = () => {
    try {
      localStorage.removeItem(rulesKey);
      status("Removed saved checks. Current checks remain until you clear the board.");
      render();
    } catch { status("Could not remove saved checks."); }
  };
  return {open, reset, forget};
})();
