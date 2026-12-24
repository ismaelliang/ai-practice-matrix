const test = require("node:test");
const assert = require("node:assert/strict");

const settings = require("../settings.js");

test("DEFAULTS contains all fields", () => {
  assert.deepEqual(settings.DEFAULTS, {
    name: "Ada Lovelace",
    email: "ada@example.com",
    theme: "system",
    fontSize: 16,
    notifications: true
  });
});

test("normalizeName trims and collapses whitespace", () => {
  assert.equal(settings.normalizeName("  Grace   Hopper  "), "Grace Hopper");
  assert.equal(settings.normalizeName("Ada"), "Ada");
  assert.equal(settings.normalizeName(null), "");
});

test("isValidEmail checks simple addresses", () => {
  assert.equal(settings.isValidEmail("ada@example.com"), true);
  assert.equal(settings.isValidEmail("a+b@sub.example.co"), true);
  assert.equal(settings.isValidEmail("bad@"), false);
  assert.equal(settings.isValidEmail("@example.com"), false);
  assert.equal(settings.isValidEmail("a b@example.com"), false);
});
