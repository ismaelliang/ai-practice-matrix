(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.ExpenseLog = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const CATEGORIES = ["food", "transport", "books", "other"];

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

  function normalizeNote(text) {
    return String(text == null ? "" : text).trim().replace(/\s+/g, " ");
  }

  function categoryLabel(category) {
    if (!category) return "";
    return category.charAt(0).toUpperCase() + category.slice(1);
  }

  function visibleExpenses(expenses, category, sort) {
    return expenses.slice();
  }

  return {
    CATEGORIES: CATEGORIES,
    formatMoney: formatMoney,
    normalizeNote: normalizeNote,
    categoryLabel: categoryLabel,
    visibleExpenses: visibleExpenses
  };
});
