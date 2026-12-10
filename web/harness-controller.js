/* Bounded controller loop over explicitly supplied text. No I/O or external tools. */
(function () {
  "use strict";
  const ACTIONS = Object.freeze(["search", "read", "answer"]);
  const ID = /^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/;
  const text = (value, max) => typeof value === "string" && value.trim().length > 0 && value.length <= max;
  const exact = (row, keys) => row && typeof row === "object" && !Array.isArray(row) &&
    Object.keys(row).length === keys.length && keys.every(key => Object.hasOwn(row, key));
  const terminal = (state, trace, extra = {}) => ({ state, trace, ...extra });

  const words = value => value.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [];
  const stopWords = new Set("a an and are as at about be by can could create did do does for from give how i in is it me make notes note of on or please show summarise summarize summary take tell that the there this to was were what when where which who why will with would document file extract".split(" "));
  function extractDocumentNotes({ query = "", document } = {}) {
    if (!text(document, 24576) || typeof query !== "string" || query.length > 4000) return { state: "invalid-input" };
    const terms = [...new Set(words(query).filter(word => word.length > 1 && !stopWords.has(word)))];
    if (!terms.length && query.trim() && !/^(?:(?:please|give me|make|take|extract|show|create)\s+)*(?:notes|summary|summari[sz]e)(?:\s+(?:this|the|document|file|it))*[.!]?$/i.test(query.trim()))
      return { state: "insufficient-evidence", excerpts: [] };
    const excerpts = [];
    for (const [index, line] of document.split(/\r\n|[\r\n]/).entries()) {
      if (!line.trim()) continue;
      const indexed = terms.length ? new Set(words(line)) : null;
      // Require every meaningful query term in a source line; never infer an answer.
      if (indexed && terms.some(word => !indexed.has(word))) continue;
      const at = indexed ? Math.max(0, line.toLowerCase().indexOf(terms[0]) - 30) : 0;
      const quote = line.slice(at, at + 480);
      // A displayed excerpt must itself still contain all the matched terms.
      const shown = indexed ? new Set(words(quote)) : null;
      if (shown && terms.some(word => !shown.has(word))) continue;
      excerpts.push({ line: index + 1, quote, clipped: at > 0 || at + quote.length < line.length });
      if (excerpts.length === 6) break;
    }
    return { state: excerpts.length ? "completed" : "insufficient-evidence", excerpts };
  }

  const documentCollectionLimits = Object.freeze({ files: 6, fileBytes: 24576, totalBytes: 98304 });

  function extractDocumentCollectionNotes({ query = "", documents } = {}) {
    const invalid = { state: "invalid-input" };
    if (!Array.isArray(documents) || !documents.length || documents.length > documentCollectionLimits.files ||
        typeof query !== "string" || query.length > 4000) return invalid;
    let total = 0;
    const encoder = new TextEncoder();
    const matches = [];
    for (const [index, entry] of documents.entries()) {
      if (!text(entry?.name, 255) || /[\p{Cc}\p{Cf}]/u.test(entry.name)) return invalid;
      const pages = entry.pages;
      if (pages !== undefined && (!Array.isArray(pages) || !pages.length || pages.length > 20 || entry.contents !== undefined))
        return invalid;
      const sections = pages === undefined ? [{ contents: entry.contents }] : pages;
      const fileMatches = [];
      let fileBytes = 0, previousPage = 0;
      for (const section of sections) {
        if (!text(section?.contents, documentCollectionLimits.fileBytes) ||
            (pages && (!Number.isInteger(section.page) || section.page <= previousPage || section.page > 20))) return invalid;
        previousPage = section.page;
        const bytes = encoder.encode(section.contents).byteLength;
        fileBytes += bytes;
        total += bytes;
        if (fileBytes > documentCollectionLimits.fileBytes || total > documentCollectionLimits.totalBytes) return invalid;
        const result = extractDocumentNotes({ query, document: section.contents });
        if (fileMatches.length < 6) {
          for (const excerpt of result.excerpts) {
            fileMatches.push({ name: entry.name, source: index + 1, ...(pages ? { page: section.page } : {}), ...excerpt });
            if (fileMatches.length === 6) break;
          }
        }
      }
      matches.push(fileMatches);
    }
    const excerpts = [];
    // Give every matching attachment a turn before showing more from an earlier one.
    for (let rank = 0; rank < 6 && excerpts.length < 6; rank++) {
      for (const result of matches) {
        if (result[rank]) excerpts.push(result[rank]);
        if (excerpts.length === 6) break;
      }
    }
    return { state: excerpts.length ? "completed" : "insufficient-evidence", excerpts };
  }

  function parseAction(raw) {
    if (typeof raw === "string") {
      if (raw.length > 8500) return null;
      try { raw = JSON.parse(raw); } catch { return null; }
    }
    if (raw?.type === "search" && exact(raw, ["type", "query"]) && text(raw.query, 180)) return raw;
    if (raw?.type === "read" && exact(raw, ["type", "id"]) && typeof raw.id === "string" && ID.test(raw.id)) return raw;
    if (raw?.type === "answer" && exact(raw, ["type", "text", "citations"]) && text(raw.text, 5000)
        && Array.isArray(raw.citations) && raw.citations.length > 0 && raw.citations.length <= 10
        && raw.citations.every(id => typeof id === "string" && ID.test(id))) return raw;
    return null;
  }

  async function runDocumentHarness({ question, sources, controller, maxTurns = 6, signal } = {}) {
    const trace = [], observations = [], approved = new Map(), opened = new Set();
    if (!text(question, 4000) || typeof controller !== "function" || !Number.isSafeInteger(maxTurns)
        || maxTurns < 1 || maxTurns > 8 || !Array.isArray(sources) || !sources.length || sources.length > 24) {
      return terminal("invalid-input", trace);
    }
    let chars = 0;
    for (const source of sources) {
      if (!exact(source, ["id", "text"]) || typeof source.id !== "string" || !ID.test(source.id)
          || approved.has(source.id) || !text(source.text, 4500)) return terminal("invalid-input", trace);
      chars += source.text.length;
      if (chars > 24000) return terminal("invalid-input", trace);
      approved.set(source.id, source.text);
    }
    for (let turn = 0; turn < maxTurns; turn++) {
      if (signal?.aborted) return terminal("cancelled", trace);
      let raw;
      try {
        // Isolate observations from adapter mutations; only approved reads reveal source text.
        raw = await controller({ question, actions: [...ACTIONS],
          observations: JSON.parse(JSON.stringify(observations)), turnsRemaining: maxTurns - turn, signal });
      } catch {
        return terminal(signal?.aborted ? "cancelled" : "controller-error", trace);
      }
      if (signal?.aborted) return terminal("cancelled", trace);
      const action = parseAction(raw);
      if (!action) return terminal("blocked", trace, { reason: "Invalid controller action." });
      if (action.type === "answer") {
        if (action.citations.some(id => !opened.has(id))) return terminal("blocked", trace, { reason: "An answer cited text that was not read." });
        return terminal("completed", trace, { answer: action.text, citations: [...new Set(action.citations)] });
      }
      if (action.type === "read") {
        if (!approved.has(action.id)) return terminal("blocked", trace, { reason: "Source is not approved." });
        opened.add(action.id);
        observations.push({ type: "read", id: action.id, text: approved.get(action.id) });
        trace.push({ type: "read", id: action.id });
      } else {
        const terms = [...new Set(words(action.query))].slice(0, 8);
        const matches = [];
        if (terms.length) for (const [id, contents] of approved) {
          const haystack = contents.toLowerCase();
          const score = terms.filter(term => haystack.includes(term)).length;
          if (score) matches.push({ id, score });
        }
        const hits = matches.sort((a, b) => b.score - a.score).slice(0, 5).map(match => match.id);
        observations.push({ type: "search", hits });
        trace.push({ type: "search", count: hits.length });
      }
    }
    return terminal("turn-limit", trace);
  }

  async function runPastedDocumentTrial({ query, document } = {}) {
    if (!text(query, 180) || !/[\p{L}\p{N}]/u.test(query) || !text(document, 24000)) {
      return terminal("invalid-input", []);
    }
    const sources = document.split(/\r?\n/).map(line => line.trim()).filter(Boolean)
      .map((line, index) => ({ id: `section-${index + 1}`, text: line }));
    // The scripted controller quotes its first hit. It does not infer an answer.
    const run = await runDocumentHarness({ question: query, sources, maxTurns: 3,
      controller: ({ observations }) => {
        if (!observations.length) return { type: "search", query };
        if (!observations[0].hits.length) throw new Error("No matching passage");
        if (observations.length === 1) return { type: "read", id: observations[0].hits[0] };
        const excerpt = observations[1];
        return { type: "answer", text: excerpt.text, citations: [excerpt.id] };
      },
    });
    return run.state === "controller-error" && run.trace.length === 1 && run.trace[0].count === 0
      ? terminal("no-match", run.trace) : run;
  }

  async function checkActionReplay(raw) {
    const fail = issue => ({ state: "failed", issue });
    if (!text(raw, 8500)) return fail("input");
    let supplied;
    try { supplied = JSON.parse(raw); } catch { return fail("input"); }
    if (!Array.isArray(supplied) || supplied.length !== 3) return fail("input");
    const [search, read, answer] = supplied.map((action) =>
      typeof action === "object" && action !== null ? parseAction(action) : null);
    const desk = "desk-hours";
    if (search?.type !== "search" || read?.type !== "read" || read.id !== desk ||
        answer?.type !== "answer" || answer.citations.length !== 1 || answer.citations[0] !== desk) {
      return fail("actions");
    }
    let missed = false;
    const replay = await runDocumentHarness({
      question: "What time does the fictional help desk open?",
      sources: [{ id: desk, text: "Help desk opening time: 9:00 AM." }],
      maxTurns: 3,
      controller: ({ observations }) => {
        if (!observations.length) return search;
        if (!observations[0].hits.includes(desk)) {
          missed = true;
          throw new Error("Fixture source not found");
        }
        return observations.length === 1 ? read : answer;
      },
    });
    if (missed) return fail("search");
    if (replay.state !== "completed") return fail("actions");
    return { state: "passed", answer: replay.answer.trim().toUpperCase() === "9:00 AM" ? "match" : "mismatch" };
  }

  const api = { runDocumentHarness, parseAction, runPastedDocumentTrial, checkActionReplay, extractDocumentNotes, extractDocumentCollectionNotes, documentCollectionLimits };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else globalThis.HaloDocumentHarness = api;
})();
