(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.Inventory = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const ITEMS = [
    { sku: "ACC-401", name: "USB-C Hub", category: "Accessories", price_cents: 5999, quantity: 4 },
    { sku: "ACC-402", name: "Mouse Pad", category: "Accessories", price_cents: 1299, quantity: 15 },
    { sku: "ACC-403", name: "Keyboard Wrist Rest", category: "Accessories", price_cents: 2999, quantity: 1 },
    { sku: "AUD-101", name: "Wireless Earbuds", category: "Audio", price_cents: 4999, quantity: 12 },
    { sku: "AUD-102", name: "Desk Speaker", category: "Audio", price_cents: 7999, quantity: 3 },
    { sku: "AUD-103", name: "Studio Headphones", category: "Audio", price_cents: 7999, quantity: 5 },
    { sku: "DESK-201", name: "Desk Lamp", category: "Desk", price_cents: 3999, quantity: 2 },
    { sku: "DESK-202", name: "Monitor Stand", category: "Desk", price_cents: 4599, quantity: 8 },
    { sku: "DESK-203", name: "Cable Tray", category: "Desk", price_cents: 2499, quantity: 3 },
    { sku: "STO-301", name: "Storage Box", category: "Storage", price_cents: 1599, quantity: 20 },
    { sku: "STO-302", name: "File Organizer", category: "Storage", price_cents: 2299, quantity: 0 },
    { sku: "STO-303", name: "Drawer Divider", category: "Storage", price_cents: 1599, quantity: 9 }
  ];

  function formatPriceCents(cents) {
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

  function sortBySku(items) {
    return items.slice().sort(function (left, right) {
      if (left.sku < right.sku) return -1;
      if (left.sku > right.sku) return 1;
      return 0;
    });
  }

  function isLowStock(item) {
    return Number.isInteger(item.quantity) && item.quantity <= 3;
  }

  function visibleItems(items, state) {
    return sortBySku(items);
  }

  return {
    ITEMS: ITEMS,
    formatPriceCents: formatPriceCents,
    sortBySku: sortBySku,
    isLowStock: isLowStock,
    visibleItems: visibleItems
  };
});
