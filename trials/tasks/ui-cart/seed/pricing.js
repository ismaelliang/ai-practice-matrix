(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.ShopPricing = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const PRODUCTS = [
    { sku: "LAMP-01", name: "Desk Lamp", price_cents: 3999 },
    { sku: "CABLE-02", name: "USB-C Cable", price_cents: 1250 },
    { sku: "NOTE-03", name: "Notebook Set", price_cents: 1500 },
    { sku: "STAND-04", name: "Laptop Stand", price_cents: 4500 }
  ];

  function formatMoney(cents) {
    if (!Number.isInteger(cents)) {
      throw new TypeError("cents must be an integer");
    }
    const sign = cents < 0 ? "-" : "";
    const absolute = Math.abs(cents);
    const dollars = Math.floor(absolute / 100);
    const remainder = String(absolute % 100).padStart(2, "0");
    const grouped = String(dollars).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return sign + "$" + grouped + "." + remainder;
  }

  function lineTotalCents(quantity, unitPriceCents) {
    return quantity * unitPriceCents;
  }

  function computeTotals(lines, promo) {
    const subtotal = lines.reduce(function (sum, line) {
      return sum + lineTotalCents(line.quantity, line.unitPriceCents);
    }, 0);
    return { subtotal: subtotal, discount: 0, tax: 0, shipping: 0, total: subtotal };
  }

  return {
    PRODUCTS: PRODUCTS,
    formatMoney: formatMoney,
    lineTotalCents: lineTotalCents,
    computeTotals: computeTotals
  };
});
