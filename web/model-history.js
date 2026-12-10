"use strict";
const HaloModelHistory = (() => {
  const KEY = "halo.model-history.openrouter.v1", MAX = 8, CAP = 1700000;
  const keys = ["prompt", "completion", "input_cache_read", "input_cache_write", "input_cache_write_1h", "internal_reasoning", "request"];
  const labels = ["Input", "Output", "Cache read", "Cache write", "1-hour cache write", "Reasoning", "Request"];
  const amount = v => Number.isFinite(v) && v >= 0 ? v : null;
  const validDate = v => Number.isSafeInteger(v) && v > 0 && v <= 4102444800000;
  const validId = s => typeof s === "string" && s.length <= 120 && /^~?[a-z0-9][a-z0-9._-]*\/[a-z0-9][a-z0-9._-]*(?::[a-z0-9][a-z0-9._-]*)?$/i.test(s);
  function valid(s, now) {
    return validDate(s?.at) && s.at <= now && Array.isArray(s.rows) && s.rows.length > 0 && s.rows.length <= 2000
      && s.rows.every(r => Array.isArray(r) && r.length === 4 && validId(r[0]) && (r[1] === null || validDate(r[1]))
        && Array.isArray(r[2]) && r[2].length === keys.length && r[2].every(n => n === null || amount(n) !== null)
        && ["listed", "delisted"].includes(r[3]))
      && new Set(s.rows.map(r => r[0])).size === s.rows.length;
  }
  function create({ storage, clock = Date.now } = {}) {
    let snapshots = [], status = "waiting";
    try {
      const raw = storage?.getItem(KEY);
      const list = raw && raw.length <= CAP ? JSON.parse(raw) : null;
      if (Array.isArray(list) && list.length <= MAX && list.every((s,i) => valid(s, clock()) && (!i || list[i-1].at < s.at))) snapshots = list;
    } catch { /* continue in memory */ }
    function observe(state) {
      status = state?.failed ? "unavailable" : "waiting";
      if (state?.failed || state?.status !== "fresh" || !Array.isArray(state.models) || state.models.length > 2000) return false;
      const next = { at: state.fetchedAt, rows: state.models.map(m => [
        m?.model, validDate(m?.createdAt) ? m.createdAt : null, keys.map(k => amount(m?.prices?.[k])),
        m?.availability === "delisted" ? "delisted" : "listed",
      ]) };
      if (!valid(next, clock())) { status = "unavailable"; return false; }
      status = "observed";
      if (snapshots.at(-1)?.at >= next.at) return false;
      snapshots = [...snapshots, next].slice(-MAX);
      let encoded = JSON.stringify(snapshots);
      while (encoded.length > CAP && snapshots.length > 1) encoded = JSON.stringify(snapshots = snapshots.slice(1));
      try { if (encoded.length <= CAP) storage?.setItem(KEY, encoded); } catch { /* memory remains available */ }
      return true;
    }
    function current() {
      const events = [], firstListedAt = new Map();
      for (const s of snapshots) {
        for (const [id, , , availability] of s.rows) {
          if (availability === "listed" && !firstListedAt.has(id)) firstListedAt.set(id, s.at);
        }
      }
      const record = (s, id, kind, details={}) => events.push({ at: s.at, id, kind, ...details });
      for (let i = snapshots.length - 1; i > 0; i--) {
        const now = snapshots[i], before = new Map(snapshots[i-1].rows.map(row => [row[0],row]));
        for (const [id, release, prices, available] of now.rows) {
          const old = before.get(id);
          before.delete(id);
          if (available === "delisted") { if (old?.[3] !== available) record(now,id,"delisted"); continue; }
          if (!old || old[3] === "delisted") {
            record(now,id,old?.[3] === "delisted" || firstListedAt.get(id) < now.at ? "returned" : "listed",{ release });
            continue;
          }
          if (release && release !== old[1]) record(now,id,"release",{release});
          prices.forEach((rate,j) => { if (rate !== old[2][j]) record(now,id,"price",{ field:labels[j], old:old[2][j], rate, unit: j === 6 ? "per request" : "per 1M tokens"}); });
        }
        for (const [id,row] of before) if (row[3] === "listed") record(now,id,"unconfirmed");
      }
      return { count:snapshots.length, status, lastAt:snapshots.at(-1)?.at ?? null, events };
    }
    return { observe, current };
  }
  function mount(root, history) {
    if (!root) return () => {};
    const d = root.ownerDocument;
    const node = (tag, text) => { const e=d.createElement(tag); e.textContent=text; return e; };
    const note=node("p",""), list=node("ol",""), label=node("label","Filter by model "), input=node("input","");
    input.type="search"; label.append(input); note.setAttribute("role","status");
    root.replaceChildren(node("summary","Model price and release history"),
      node("p","OpenRouter public catalogue only. Prices are in USD. Up to eight observations are stored in this browser."), note,label,list);
    const date = n => new Date(n).toISOString().slice(0,10);
    const checked = n => new Date(n).toISOString().slice(0,16).replace("T"," ");
    const money = n => n === null ? "not published" : "$" + Number(n.toPrecision(8));
    function render() {
      const s=history.current();
      note.textContent=(s.status==="unavailable"?"Catalogue unavailable; existing observations kept. ":
        s.count<2?"Refresh the catalogue twice to compare observations. ":"")+(s.lastAt ? "Last successful check: "+checked(s.lastAt)+" UTC." : "");
      const visible=s.events.filter(e=>e.id.toLowerCase().includes(input.value.trim().slice(0,120).toLowerCase())).slice(0,40);
      list.replaceChildren(...visible.map(e => node("li",checked(e.at)+" UTC · "+e.id+" · "+
        (e.kind==="unconfirmed"?"Not seen in this refresh; delisting not confirmed.":e.kind==="delisted"?"Explicitly marked delisted by the source.":(e.kind==="listed" || e.kind==="returned")?
          (e.kind==="returned"?"Seen again in catalogue":"First seen in saved observations")+(e.release?"; source release date "+date(e.release):"")+".":e.kind==="release"?"Release metadata updated to "+date(e.release)+".":e.field+": "+money(e.old)+" → "+money(e.rate)+" "+e.unit))));
      if(s.count>=2&&!visible.length) list.replaceChildren(node("li","No matching changes in saved observations."));
    }
    input.addEventListener("input",render); render(); return render;
  }
  return { create,mount };
})();
if (typeof module !== "undefined" && module.exports) module.exports=HaloModelHistory;
