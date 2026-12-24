const test = require("node:test");
const assert = require("node:assert/strict");

const board = require("../board.js");

test("normalizeTitle trims and collapses whitespace", () => {
  assert.equal(board.normalizeTitle("  Pay   the\trent  "), "Pay the rent");
  assert.equal(board.normalizeTitle("Plain"), "Plain");
  assert.equal(board.normalizeTitle(null), "");
});

test("priorityRank orders low < medium < high", () => {
  assert.equal(board.priorityRank("low"), 0);
  assert.equal(board.priorityRank("medium"), 1);
  assert.equal(board.priorityRank("high"), 2);
  assert.equal(board.priorityRank("unknown"), -1);
});

test("PRIORITIES contains the three levels", () => {
  assert.deepEqual(board.PRIORITIES, ["low", "medium", "high"]);
});
