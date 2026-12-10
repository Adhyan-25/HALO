const { test } = require('node:test');
const assert = require('node:assert/strict');
const { describe } = require('../web/desktop-updates.js');

test('up-to-date status is explicit and cannot install', () => {
  const view = describe({ state: 'up_to_date', current_version: '0.3.0', supported: true });
  assert.equal(view.title, 'Up to date');
  assert.equal(view.install, false);
  assert.equal(view.checkDisabled, false);
});
test('available version offers Update & restart', () => {
  const view = describe({ state: 'available', current_version: '0.3.0', latest_version: '0.4.0', supported: true });
  assert.match(view.title, /0.4.0/);
  assert.equal(view.install, true);
  assert.equal(view.installLabel, 'Update & restart');
});
test('offline check is recoverable and cannot install', () => {
  const view = describe({ state: 'error', error: 'Check your connection.', supported: true });
  assert.equal(view.checkDisabled, false);
  assert.equal(view.install, false);
  assert.equal(view.detail, 'Check your connection.');
});
test('download status prevents repeat actions and shows progress', () => {
  const view = describe({ state: 'downloading', progress: 42, supported: true });
  assert.match(view.title, /42%/);
  assert.equal(view.checkDisabled, true);
  assert.equal(view.installDisabled, true);
});
test('development builds do not offer executable replacement', () => {
  assert.equal(describe({ state: 'available', latest_version: '0.4.0', supported: false }).install, false);
});

test('install locks tasks immediately and unlocks them after a download failure', async () => {
  const updates = require('../web/desktop-updates.js');
  const elements = new Map();
  function element(selector) {
    if (!elements.has(selector)) elements.set(selector, { dataset: {}, events: {}, addEventListener(name, fn) { this.events[name] = fn; } });
    return elements.get(selector);
  }
  const workflows = [{ disabled: false }, { disabled: false }];
  const originalDocument = global.document, originalFetch = global.fetch;
  const dialog = { querySelector: element, addEventListener() {}, setAttribute() {} };
  element('#updates-open').hasAttribute = () => false;
  global.document = { querySelector: element, querySelectorAll: () => workflows,
    createElement: () => dialog, body: { append() {} } };
  let finishInstall;
  let busy = true;
  global.fetch = async (url) => {
    if (url.endsWith('/install')) return new Promise(resolve => { finishInstall = resolve; });
    return { ok: true, json: async () => ({ state: 'available', current_version: '0.3.0', latest_version: '0.4.0', supported: true }) };
  };
  try {
    updates.start(() => busy);
    await new Promise(resolve => setImmediate(resolve));
    element('#update-install').events.click();
    assert.equal(finishInstall, undefined);
    assert.equal(updates.isInstalling(), false);
    assert.match(element('#update-detail').textContent, /current task/);
    busy = false;
    element('#update-install').events.click();
    assert.equal(updates.isInstalling(), true);
    assert.ok(workflows.every(button => button.disabled));
    finishInstall({ ok: true, json: async () => ({ state: 'available', current_version: '0.3.0', latest_version: '0.4.0', supported: true, error: 'Download failed.' }) });
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(updates.isInstalling(), false);
    assert.ok(workflows.every(button => !button.disabled));
  } finally {
    global.document = originalDocument;
    global.fetch = originalFetch;
  }
});
