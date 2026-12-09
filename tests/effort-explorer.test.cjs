const test = require('node:test');
const assert = require('node:assert/strict');
const { rowsFor, models } = require('../web/effort-data.js');
test('records explicit model-specific capability and does not guess for unknown models', () => {
  assert.equal(rowsFor('gpt-6.2-astra').find(row => row.level === 'none').support, 'Unsupported');
  assert.equal(rowsFor('claude-opus-4-6').find(row => row.level === 'xhigh').support, 'Unsupported');
  assert.equal(rowsFor('unlisted-model').length, 0);
  for (const model of models) assert.match(model.source, /^https:\/\//);
});
test('published metrics retain methodology and cannot imply comparability', () => {
  const rows = rowsFor('gpt-5.4');
  assert.match(rows.find(row => row.level === 'none').quality, /OmniDocBench.*0\.109/);
  assert.match(rows.find(row => row.level === 'xhigh').quality, /MMMU-Pro.*81\.2%/);
  for (const row of rows) {
    assert.equal(row.latency, row.support === 'Unsupported' ? 'Not applicable' : 'Not available per setting');
    assert.equal(row.usage, row.support === 'Unsupported' ? 'Not applicable' : 'Not available per setting');
    if (!['Not available per setting', 'Not applicable'].includes(row.quality)) assert.match(row.scope, /not comparable/i);
  }
});

test('documents both exact native Groq GPT-OSS models without claiming measured gains', () => {
  for (const modelId of ['groq:openai/gpt-oss-20b', 'groq:openai/gpt-oss-120b']) {
    const model = models.find(item => item.id === modelId);
    assert.ok(model, modelId);
    assert.match(model.endpoint, /Groq Chat Completions API.*reasoning_effort/);
    assert.equal(model.source, 'https://console.groq.com/docs/api-reference');
    assert.deepEqual(rowsFor(modelId).filter(row => row.support.startsWith('Supported')).map(row => [row.level, row.support]), [
      ['low', 'Supported'], ['medium', 'Supported (default)'], ['high', 'Supported'],
    ]);
    for (const row of rowsFor(modelId).filter(row => row.support.startsWith('Supported'))) {
      assert.deepEqual([row.quality, row.latency, row.usage], Array(3).fill('Not available per setting'));
    }
  }
});
