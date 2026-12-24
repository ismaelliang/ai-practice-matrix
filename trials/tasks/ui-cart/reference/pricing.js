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
  const VALID_PROMOS = ["SAVE10", "FREESHIP"];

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

  function normalizePromo(value) {
    if (typeof value !== "string") {
      return null;
    }
    const code = value.trim().toUpperCase();
    return VALID_PROMOS.includes(code) ? code : null;
  }

  function computeTotals(lines, promo) {
    const code = normalizePromo(promo);
    const subtotal = lines.reduce(function (sum, line) {
      return sum + lineTotalCents(line.quantity, line.unitPriceCents);
    }, 0);
    const discount = code === "SAVE10" ? Math.floor((subtotal * 10 + 50) / 100) : 0;
    const discounted = subtotal - discount;
    const tax = Math.floor((discounted * 825 + 5000) / 10000);
    const shipping =
      lines.length === 0 || code === "FREESHIP" || discounted >= 5000 ? 0 : 699;
    return {
      subtotal: subtotal,
      discount: discount,
      tax: tax,
      shipping: shipping,
      total: discounted + tax + shipping
    };
  }

  return {
    PRODUCTS: PRODUCTS,
    VALID_PROMOS: VALID_PROMOS,
    formatMoney: formatMoney,
    lineTotalCents: lineTotalCents,
    normalizePromo: normalizePromo,
    computeTotals: computeTotals
  };
});
