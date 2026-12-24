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
  const PAGE_SIZE = 5;
  const SORT_COLUMNS = ["name", "sku", "price", "qty"];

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

  function compareText(left, right) {
    const a = String(left).toLowerCase();
    const b = String(right).toLowerCase();
    if (a < b) return -1;
    if (a > b) return 1;
    return 0;
  }

  function sortBySku(items) {
    return items.slice().sort(function (left, right) {
      return compareText(left.sku, right.sku);
    });
  }

  function isLowStock(item) {
    return Number.isInteger(item.quantity) && item.quantity <= 3;
  }

  function filterItems(items, state) {
    const query = String((state && state.search) || "").trim().toLowerCase();
    const category = (state && state.category) || "All";
    return items.filter(function (item) {
      if (category !== "All" && item.category !== category) {
        return false;
      }
      if (!query) {
        return true;
      }
      return (
        item.name.toLowerCase().indexOf(query) !== -1 ||
        item.sku.toLowerCase().indexOf(query) !== -1
      );
    });
  }

  function primaryCompare(left, right, column) {
    if (column === "name") return compareText(left.name, right.name);
    if (column === "sku") return compareText(left.sku, right.sku);
    if (column === "price") return left.price_cents - right.price_cents;
    if (column === "qty") return left.quantity - right.quantity;
    return 0;
  }

  function sortItems(items, column, direction) {
    const activeColumn = SORT_COLUMNS.indexOf(column) >= 0 ? column : "sku";
    const descending = direction === "descending";
    return items.slice().sort(function (left, right) {
      const primary = primaryCompare(left, right, activeColumn);
      if (primary !== 0) {
        return descending ? -primary : primary;
      }
      return compareText(left.sku, right.sku);
    });
  }

  function visibleItems(items, state) {
    const filtered = filterItems(items, state);
    return sortItems(
      filtered,
      (state && state.sortColumn) || "sku",
      (state && state.sortDirection) || "ascending"
    );
  }

  function summaryText(matching, lowStock) {
    return (
      matching +
      (matching === 1 ? " matching item" : " matching items") +
      ", " +
      lowStock +
      " low stock"
    );
  }

  function buildView(items, state) {
    const matched = visibleItems(items, state);
    const lowStock = matched.filter(isLowStock).length;
    const totalPages = Math.max(1, Math.ceil(matched.length / PAGE_SIZE));
    const page = Math.min(Math.max(1, state.page || 1), totalPages);
    const start = (page - 1) * PAGE_SIZE;
    return {
      all: matched,
      items: matched.slice(start, start + PAGE_SIZE),
      page: page,
      totalPages: totalPages,
      matching: matched.length,
      lowStock: lowStock,
      summary: summaryText(matched.length, lowStock)
    };
  }

  return {
    ITEMS: ITEMS,
    PAGE_SIZE: PAGE_SIZE,
    SORT_COLUMNS: SORT_COLUMNS,
    formatPriceCents: formatPriceCents,
    sortBySku: sortBySku,
    isLowStock: isLowStock,
    filterItems: filterItems,
    sortItems: sortItems,
    visibleItems: visibleItems,
    buildView: buildView
  };
});
