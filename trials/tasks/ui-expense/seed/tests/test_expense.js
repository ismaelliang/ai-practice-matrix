const test = require("node:test");
const assert = require("node:assert/strict");

const expense = require("../expense.js");

test("formatMoney renders cents with grouping and two decimals", () => {
  assert.equal(expense.formatMoney(0), "$0.00");
  assert.equal(expense.formatMoney(1250), "$12.50");
  assert.equal(expense.formatMoney(123456), "$1,234.56");
  assert.equal(expense.formatMoney(-250), "-$2.50");
  assert.throws(() => expense.formatMoney(1.5), TypeError);
});

test("normalizeNote trims and collapses whitespace", () => {
  assert.equal(expense.normalizeNote("  Lunch   with\tthe team  "), "Lunch with the team");
  assert.equal(expense.normalizeNote(""), "");
  assert.equal(expense.normalizeNote(null), "");
});

test("CATEGORIES and labels", () => {
  assert.deepEqual(expense.CATEGORIES, ["food", "transport", "books", "other"]);
  assert.equal(expense.categoryLabel("food"), "Food");
  assert.equal(expense.categoryLabel("transport"), "Transport");
});
