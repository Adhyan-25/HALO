const test = require('node:test');
const assert = require('node:assert/strict');
const RelayLinks = require('../web/link-previews.js');

function textNode(tagName) {
  const node = {
    tagName,
    children: [],
    attributes: {},
    className: '',
    href: undefined, target: undefined, rel: undefined, title: undefined,
    _text: '',
    get textContent() { return this._text + this.children.map(child => typeof child === 'string' ? child : child.textContent).join(''); },
    set textContent(value) { this._text = String(value); this.children = []; },
    appendChild(child) { this.children.push(child); return child; },
    append(...children) { this.children.push(...children); },
    setAttribute(name, value) { this.attributes[name] = value; }
  };
  return node;
}

function withDocument(run) {
  const previous = global.document;
  global.document = { createElement: textNode, createTextNode: value => ({ textContent: value }) };
  try { return run(); } finally {
    if (previous === undefined) delete global.document;
    else global.document = previous;
  }
}

test('collects safe HTTP(S) links with normalized Unicode URL and source note excerpt', () => {
  const entries = RelayLinks.collect([
    { id: 'S1', text: 'See https://例え.テスト/道?x=1).' },
    { id: 'S2', text: 'Use http://example.com/path.' },
    { id: 'S3', text: 'No https://name:pass@example.com, javascript:alert(1), data:text/plain,x, or file:///tmp/a.' }
  ]);
  assert.equal(entries.length, 2);
  assert.equal(entries[0].host, 'xn--r8jz45g.xn--zckzah');
  assert.equal(entries[0].url, 'https://xn--r8jz45g.xn--zckzah/%E9%81%93?x=1');
  assert.equal(entries[0].sourceId, 'S1');
  assert.match(entries[0].excerpt, /https:/);
});

test('strips sentence punctuation but keeps balanced parenthesized URL paths', () => {
  const entries = RelayLinks.collect([
    { id: 'A', text: 'https://example.com/path_(one).' },
    { id: 'B', text: 'https://example.com/other?!' }
  ]);
  assert.deepEqual(entries.map(entry => entry.url), [
    'https://example.com/path_(one)',
    'https://example.com/other'
  ]);
});

test('deduplicates normalized destinations and caps results at six', () => {
  const evidence = [
    { id: 'first', text: 'https://EXAMPLE.com/a' },
    { id: 'duplicate', text: 'https://example.com/a' },
    ...Array.from({ length: 6 }, (_, i) => ({ id: String(i), text: `https://site${i}.example/path` }))
  ];
  const entries = RelayLinks.collect(evidence);
  assert.equal(entries.length, 6);
  assert.equal(entries[0].sourceId, 'first');
});

test('render returns null when evidence has no safe URL', () => {
  assert.equal(RelayLinks.render([{ id: 'S1', text: 'javascript:alert(1)' }]), null);
});

test('render builds a collapsed disclosure with honest source-note cards', () => {
  const disclosure = withDocument(() => RelayLinks.render([
    { id: 'N7', text: 'Reference https://example.com/a).' }
  ]));
  assert.equal(disclosure.tagName, 'details');
  assert.equal(disclosure.className, 'source-links');
  assert.equal(disclosure.attributes.open, undefined);
  const summary = disclosure.children[0];
  assert.match(summary.textContent, /Links from your notes \(1\)/);
  const card = disclosure.children[1].children[0];
  const link = card.children[0];
  assert.equal(link.href, 'https://example.com/a');
  assert.equal(link.target, '_blank');
  assert.equal(link.rel, 'noopener noreferrer');
  assert.equal(link.children[0].textContent, 'example.com');
  assert.match(card.textContent, /From your notes/);
  assert.match(card.textContent, /N7/);
  assert.match(card.textContent, /Reference https:\/\/example.com\/a\)\./);
});



