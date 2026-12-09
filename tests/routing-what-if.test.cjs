const test = require("node:test");
const assert = require("node:assert/strict");
const { compare } = require("../web/routing-what-if");
const fixtures = require("./routing-what-if-fixtures.json");

test("both browser policies match the Python reference scenarios", () => {
  for (const { assumptions, expected } of fixtures) assert.deepEqual(compare(assumptions), expected);
});

test("invalid values cannot silently select a different scenario", () => {
  const { assumptions } = fixtures[0];
  for (const bad of [NaN, Infinity, -1, 2.5, "12", 1001]) {
    assert.throws(() => compare({ ...assumptions, requests: bad }), RangeError);
  }
  assert.throws(() => compare({ ...assumptions, retries: 4 }), RangeError);
});
