const test = require("node:test");
const assert = require("node:assert/strict");

const dialog = require("../dialog.js");

test("DEFAULTS has name and email", () => {
  assert.deepEqual(dialog.DEFAULTS, {
    name: "Ada Lovelace",
    email: "ada@example.com"
  });
});

test("normalizeName trims surrounding whitespace only", () => {
  assert.equal(dialog.normalizeName("  Grace  Hopper  "), "Grace  Hopper");
  assert.equal(dialog.normalizeName("Ada"), "Ada");
  assert.equal(dialog.normalizeName(null), "");
});

test("isValidEmail accepts simple addresses and rejects invalid ones", () => {
  assert.equal(dialog.isValidEmail("ada@example.com"), true);
  assert.equal(dialog.isValidEmail("a.b+c@sub.example.co"), true);
  assert.equal(dialog.isValidEmail("bad@"), false);
  assert.equal(dialog.isValidEmail("@example.com"), false);
  assert.equal(dialog.isValidEmail("a b@example.com"), false);
  assert.equal(dialog.isValidEmail(""), false);
});
