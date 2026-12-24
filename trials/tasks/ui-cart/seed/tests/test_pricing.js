const test = require("node:test");
const assert = require("node:assert/strict");

const pricing = require("../pricing.js");

test("formatMoney renders cents with two decimals", () => {
  assert.equal(pricing.formatMoney(0), "$0.00");
  assert.equal(pricing.formatMoney(5), "$0.05");
  assert.equal(pricing.formatMoney(1999), "$19.99");
  assert.equal(pricing.formatMoney(123456), "$1,234.56");
  assert.equal(pricing.formatMoney(-1250), "-$12.50");
  assert.throws(() => pricing.formatMoney(12.5), TypeError);
});

test("lineTotalCents multiplies quantity by unit price", () => {
  assert.equal(pricing.lineTotalCents(1, 3999), 3999);
  assert.equal(pricing.lineTotalCents(3, 1250), 3750);
  assert.equal(pricing.lineTotalCents(0, 4500), 0);
});

test("PRODUCTS expose sku, name and price_cents", () => {
  const skus = pricing.PRODUCTS.map((product) => product.sku);
  assert.equal(new Set(skus).size, skus.length);
  for (const product of pricing.PRODUCTS) {
    assert.equal(typeof product.name, "string");
    assert.ok(Number.isInteger(product.price_cents) && product.price_cents > 0);
  }
});
