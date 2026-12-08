(function () {
  "use strict";

  const MAX_LINKS = 6;
  const MAX_EXCERPT = 180;
  const URL_PATTERN = /https?:\/\/[^\s<>"'`]+/giu;
  const TRAILING_PUNCTUATION = /[.,!?;:]+$/u;

  function cleanCandidate(candidate) {
    let value = candidate.replace(TRAILING_PUNCTUATION, "");
    const pairs = [["(", ")"], ["[", "]"], ["{", "}"]];
    for (const [open, close] of pairs) {
      while (value.endsWith(close)) {
        const opens = (value.match(new RegExp("\\" + open, "gu")) || []).length;
        const closes = (value.match(new RegExp("\\" + close, "gu")) || []).length;
        if (closes <= opens) break;
        value = value.slice(0, -1);
      }
    }
    return value;
  }

  function collect(evidence) {
    if (!Array.isArray(evidence)) return [];
    const entries = [];
    const seen = new Set();
    for (const source of evidence) {
      if (!source || typeof source.text !== "string") continue;
      URL_PATTERN.lastIndex = 0;
      let match;
      while ((match = URL_PATTERN.exec(source.text)) && entries.length < MAX_LINKS) {
        const candidate = cleanCandidate(match[0]);
        let parsed;
        try { parsed = new URL(candidate); } catch { continue; }
        if (!/^https?:$/u.test(parsed.protocol) || parsed.username || parsed.password) continue;
        const url = parsed.href;
        if (seen.has(url)) continue;
        seen.add(url);
        const excerpt = source.text.trim();
        entries.push({
          url,
          host: parsed.host,
          sourceId: String(source.id ?? "Source"),
          excerpt: excerpt.length > MAX_EXCERPT ? excerpt.slice(0, MAX_EXCERPT - 1).trimEnd() + "…" : excerpt
        });
      }
      if (entries.length >= MAX_LINKS) break;
    }
    return entries;
  }

  function render(evidence) {
    const entries = collect(evidence);
    if (!entries.length) return null;

    const disclosure = document.createElement("details");
    disclosure.className = "source-links";
    const summary = document.createElement("summary");
    summary.textContent = `Links from your notes (${entries.length})`;
    disclosure.appendChild(summary);

    const list = document.createElement("div");
    list.className = "source-links-list";
    for (const entry of entries) {
      const card = document.createElement("article");
      card.className = "source-link-card";
      const link = document.createElement("a");
      link.href = entry.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.title = `Open ${entry.url}`;
      link.setAttribute("aria-label", `Open ${entry.url} from source ${entry.sourceId}`);
      const host = document.createElement("strong");
      host.className = "source-link-host";
      host.textContent = entry.host;
      const destination = document.createElement("span");
      destination.className = "source-link-url";
      destination.textContent = entry.url;
      link.appendChild(host);
      link.appendChild(destination);

      const note = document.createElement("p");
      note.className = "source-link-note";
      const caption = document.createElement("span");
      caption.className = "source-link-caption";
      caption.textContent = "From your notes";
      const source = document.createElement("span");
      source.className = "source-link-id";
      source.textContent = entry.sourceId;
      const excerpt = document.createElement("span");
      excerpt.className = "source-link-excerpt";
      excerpt.textContent = entry.excerpt;
      note.appendChild(caption);
      note.appendChild(document.createTextNode(" · "));
      note.appendChild(source);
      note.appendChild(document.createTextNode(" — "));
      note.appendChild(excerpt);
      card.appendChild(link);
      card.appendChild(note);
      list.appendChild(card);
    }
    disclosure.appendChild(list);
    return disclosure;
  }

  const api = { collect, render };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else globalThis.RelayLinks = api;
})();


