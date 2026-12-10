const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');

const page = () => readFileSync(join(__dirname, '../web/plan-comparison.html'), 'utf8');

test('comparison distinguishes consumer plans, credits, model charges and free API access', () => {
  const html = page();
  const sections = ['subscriptions', 'credits', 'api-pricing', 'api-free'];
  for (const section of sections) {
    assert.match(html, new RegExp('<section id="' + section + '" aria-labelledby="' + section + '-title"'));
    assert.match(html, new RegExp('href="#' + section + '"'));
  }
  assert.equal(new Set([...html.matchAll(/id="([^"]+)"/g)].map(([, id]) => id)).size, [...html.matchAll(/id="([^"]+)"/g)].length);
  assert.match(html, /datetime="2026-12-09"/);
  assert.match(html, /per million (?:uncached )?(?:input and output )?tokens/i);
  assert.match(html, /U\.S\. USD/);
  assert.doesNotMatch(html, /<(?:script)[^>]+src="https?:/i);
});

test('the selected credit eligibility and API model caveats point to first-party sources', () => {
  const html = page();
  for (const provider of [
    'developers.openai.com/api/docs/guides/chatgpt-api-credits',
    'platform.claude.com/docs/en/about-claude/api-credits-for-subscribers',
    'one.google.com/about/google-ai-plans/',
    'aistudio.google.com/docs/pricing',
    'ai.google.dev/gemini-api/docs/rate-limits',
  ]) assert.ok(html.includes('https://' + provider), provider);
  assert.match(html, /more than 272,000 input tokens/);
  assert.match(html, /thinking tokens/);
  assert.match(html, /No general free tier verified/);
});

test('Sol shows both standard price tiers next to the input threshold', () => {
  const sol = page().match(/<article class="plan-card">\s*<h3>GPT-6\.2 Sol<\/h3>[\s\S]*?<\/article>/)?.[0];
  assert.ok(sol);
  assert.match(sol, /<dt>Short-context input<\/dt><dd>\$2\.00 \/ 1M<\/dd>/);
  assert.match(sol, /<dt>Short-context output<\/dt><dd>\$10\.00 \/ 1M<\/dd>/);
  assert.match(sol, /<dt>Long-context input<\/dt><dd>\$4\.00 \/ 1M<\/dd>/);
  assert.match(sol, /<dt>Long-context output<\/dt><dd>\$15\.00 \/ 1M<\/dd>/);
  assert.match(sol, /more than 272,000 input tokens[\s\S]*?entire request/);
});
