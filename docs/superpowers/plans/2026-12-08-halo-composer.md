# HALO Composer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Place HALO's question field, source control, model picker, and send arrow in one compact composer.

**Architecture:** Reuse the existing HTML textarea, `details#source-notes`, `#primary-trigger` model dialog trigger, and submit button. Change the markup order and composer-specific CSS; preserve existing JavaScript behavior.

**Tech Stack:** HTML, CSS, vanilla JavaScript.

**Spec:** `docs/superpowers/specs/2026-12-08-halo-composer-design.md`

## Global Constraints

- Do not add file upload or change model routing.
- Preserve current source-notes and model-picker interactions.
- The send arrow remains at the far right of the composer toolbar.
- Remove the focus border from the question field only; preserve keyboard focus indicators elsewhere.

## Review Focus

- Narrow mobile viewport: toolbar controls remain visible and do not overlap the send button.
- Keyboard use: plus, model, and send controls remain focusable and labeled.
- Source notes: opening the plus control exposes the existing notes field and validation still opens it when required.

---

### Task 1: Update composer markup and styling

**Files:**
- Modify: `web/workbench.html`
- Modify: `web/style.css`

**Interfaces:**
- Reuse existing `#goal`, `#source-notes`, `#primary-trigger`, `#run-button`, and `#task-form` IDs.
- Keep all `web/app.js` event hooks and form names intact.

- [ ] Move the model trigger into the lower composer toolbar while preserving its `#primary-trigger` ID and accessible label.
- [ ] Convert the source-notes summary into the plus control in that toolbar; retain `details#source-notes`, its `#notes` textarea, and `#notes-meta`.
- [ ] Keep `#run-button` at the toolbar's right edge with its existing upward arrow.
- [ ] Style the textarea and toolbar as one rounded composer surface; keep the question focus outline suppressed and leave other focus indicators unchanged.
- [ ] Review the diff for preserved IDs, form names, and responsive toolbar layout.
