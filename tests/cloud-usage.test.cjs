const test = require('node:test');
const assert = require('node:assert/strict');
const { cloudActive, describe } = require('../web/cloud-usage.js');

const local = { provider: 'ollama', isCloud: false };
const cloud = { provider: 'openai', isCloud: true };
const demo = { provider: 'sim', isCloud: true };

test('cloud usage follows the effective policy, excluding simulated cloud', () => {
  assert.equal(cloudActive(local, demo, 'adaptive'), false);
  assert.equal(cloudActive(local, cloud, 'adaptive'), true);
  assert.equal(cloudActive(local, cloud, 'local'), false);
  assert.equal(cloudActive(cloud, local, 'strong'), false);
  assert.equal(cloudActive(cloud, local, 'local'), true);
  assert.equal(cloudActive(local, cloud, 'strong'), true);
});

test('unknown usage is never displayed as zero', () => {
  for (const tokens of [null, undefined, NaN, -1]) {
    assert.equal(describe(tokens, 5000).label, 'Unknown');
  }
});

test('the label and fill show remaining allowance', () => {
  assert.equal(describe(1000, 5000).label, '80% left');
  assert.equal(describe(1000, 5000).fill, 80);
  assert.equal(describe(0, 5000).label, '100% left');
  assert.equal(describe(25, 5000).label, '99.5% left');
  assert.equal(describe(1250, 5000).label, '75% left');
});

test('exhausted and exceeded allowances never become negative remaining usage', () => {
  assert.equal(describe(5000, 5000).label, '0% left');
  assert.equal(describe(6000, 5000).label, '0% left');
  assert.equal(describe(6000, 5000).fill, 0);
});

test('zero or invalid budgets do not produce infinity or a false percentage', () => {
  assert.equal(describe(0, 0).label, '0% left');
  assert.equal(describe(2, 0).label, '0% left');
  assert.equal(describe(2, NaN).label, 'Set limit');
  assert.equal(describe(2, -100).label, 'Set limit');
});
