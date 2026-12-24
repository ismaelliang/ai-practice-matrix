const test = require("node:test");
const assert = require("node:assert/strict");

const inventory = require("../inventory.js");

test("formatPriceCents renders cents with grouping and two decimals", () => {
  assert.equal(inventory.formatPriceCents(0), "$0.00");
  assert.equal(inventory.formatPriceCents(1299), "$12.99");
  assert.equal(inventory.formatPriceCents(129900), "$1,299.00");
  assert.equal(inventory.formatPriceCents(-250), "-$2.50");
  assert.throws(() => inventory.formatPriceCents(1.5), TypeError);
});

test("sortBySku sorts without mutating the input", () => {
  const input = [inventory.ITEMS[5], inventory.ITEMS[0], inventory.ITEMS[2]];
  const before = input.slice();
  const sorted = inventory.sortBySku(input);
  assert.deepEqual(
    sorted.map((item) => item.sku),
    ["ACC-401", "ACC-403", "AUD-103"]
  );
  assert.deepEqual(input, before);
});

test("isLowStock treats quantity 3 and below as low stock", () => {
  assert.equal(inventory.isLowStock({ quantity: 0 }), true);
  assert.equal(inventory.isLowStock({ quantity: 3 }), true);
  assert.equal(inventory.isLowStock({ quantity: 4 }), false);
  assert.equal(inventory.isLowStock({ quantity: 15 }), false);
});

test("ITEMS are unique and use known categories", () => {
  const skus = inventory.ITEMS.map((item) => item.sku);
  assert.equal(new Set(skus).size, skus.length);
  const categories = new Set(["Audio", "Desk", "Storage", "Accessories"]);
  for (const item of inventory.ITEMS) {
    assert.ok(categories.has(item.category));
    assert.ok(Number.isInteger(item.price_cents) && item.price_cents > 0);
    assert.ok(Number.isInteger(item.quantity) && item.quantity >= 0);
  }
});
