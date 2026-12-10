"use strict";

const answerMarkdown = (() => {
  const md = window.markdownit?.({ html: false, maxNesting: 24 });
  if (!md) return null;
  // Answers are untrusted. Don't navigate to local app routes or fetch answer-supplied media.
  md.validateLink = url => /^https?:\/\//i.test(url);
  md.renderer.rules.image = (tokens, i) => md.utils.escapeHtml(tokens[i].content);
  md.renderer.rules.link_open = (tokens, i, options, _env, renderer) => {
    tokens[i].attrSet("target", "_blank");
    tokens[i].attrSet("rel", "noopener noreferrer");
    return renderer.renderToken(tokens, i, options);
  };
  md.renderer.rules.table_open = () => '<div class="assistant-table assistant-overflow"><table>';
  md.renderer.rules.table_close = () => "</table></div>";
  const fence = md.renderer.rules.fence;
  md.renderer.rules.fence = (...args) =>
    fence(...args).replace("<pre>", '<pre class="assistant-code assistant-overflow">');
  const codeBlock = md.renderer.rules.code_block;
  md.renderer.rules.code_block = (...args) =>
    codeBlock(...args).replace("<pre>", '<pre class="assistant-code assistant-overflow">');

  const maxFormula = 8192;
  function closingDelimiter(source, close, start, end) {
    for (let i = start; i < end; i++) {
      if (source.startsWith(close, i)) return i;
      if (source[i] === "\\") i++;
    }
    return -1;
  }

  md.inline.ruler.before("escape", "answer_math_inline", (state, silent) => {
    const { src, pos, posMax } = state;
    const bracket = src.startsWith("\\(", pos);
    const dollar = !bracket && src[pos] === "$" && src[pos + 1] !== "$" && src[pos - 1] !== "$";
    if (!bracket && !dollar) return false;
    const open = bracket ? "\\(" : "$";
    const close = bracket ? "\\)" : "$";
    const start = pos + open.length;
    if (dollar && (!src[start] || /\s/.test(src[start]))) return false;
    const end = closingDelimiter(src, close, start, Math.min(posMax, start + maxFormula));
    if (end <= start || (dollar && (/\s/.test(src[end - 1]) || /[\d$]/.test(src[end + 1] || "")))) return false;
    const expression = src.slice(start, end);
    if (expression.includes("\n")) return false;
    if (!silent) {
      const token = state.push("answer_math_inline", "", 0);
      token.content = expression;
      token.markup = src.slice(pos, end + close.length);
    }
    state.pos = end + close.length;
    return true;
  });

  md.block.ruler.before("fence", "answer_math_block", (state, startLine, endLine, silent) => {
    const from = state.bMarks[startLine] + state.tShift[startLine];
    if (state.sCount[startLine] - state.blkIndent >= 4) return false;
    const first = state.src.slice(from, state.eMarks[startLine]);
    const close = first.startsWith("$$") ? "$$" : first.startsWith("\\[") ? "\\]" : "";
    if (!close) return false;
    const parts = [];
    let line = startLine;
    let part = first.slice(2);
    let chars = 0;
    for (; line < endLine; line++) {
      if (line !== startLine) {
        if (state.sCount[line] < state.blkIndent) return false;
        part = state.src.slice(state.bMarks[line] + state.tShift[line], state.eMarks[line]);
      }
      chars += part.length + 1;
      if (chars > maxFormula) return false;
      const end = closingDelimiter(part, close, 0, part.length);
      if (end >= 0) {
        if (part.slice(end + close.length).trim()) return false;
        if (silent) return true;
        parts.push(part.slice(0, end));
        const token = state.push("answer_math_block", "", 0);
        token.content = parts.join("\n").trim();
        token.markup = first.slice(0, 2) + parts.join("\n") + close;
        state.line = line + 1;
        return true;
      }
      parts.push(part);
    }
    return false;
  }, { alt: ["paragraph", "reference", "blockquote"] });

  function printMath(token, displayMode) {
    let content;
    try {
      content = katex.renderToString(token.content, {
        output: "mathml", displayMode, trust: false, maxExpand: 200, maxSize: 12,
      });
    } catch {
      content = md.utils.escapeHtml(token.markup);
    }
    return displayMode
      ? `<div class="assistant-math assistant-overflow">${content}</div>`
      : `<span class="assistant-inline-math">${content}</span>`;
  }
  md.renderer.rules.answer_math_inline = (tokens, i) => printMath(tokens[i], false);
  md.renderer.rules.answer_math_block = (tokens, i) => printMath(tokens[i], true);
  return md;
})();

function renderAssistantMarkdown(target, text) {
  const source = String(text);
  if (!answerMarkdown) {
    target.textContent = source;
    return;
  }
  // Only the parser/KaTeX output enters the template, never the raw answer.
  const template = document.createElement("template");
  try {
    template.innerHTML = answerMarkdown.render(source);
  } catch {
    target.textContent = source;
    return;
  }
  for (const header of template.content.querySelectorAll("thead th")) header.scope = "col";
  for (const scroller of template.content.querySelectorAll(".assistant-overflow")) {
    scroller.tabIndex = 0;
    scroller.setAttribute("role", "region");
    scroller.setAttribute("aria-label",
      scroller.classList.contains("assistant-table") ? "Answer table" :
      scroller.classList.contains("assistant-math") ? "Displayed equation" : "Code block");
  }
  target.replaceChildren(template.content);
}
