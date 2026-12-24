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

  function isLeapYear(year) {
    return (year % 4 === 0 && year % 100 !== 0) || year % 400 === 0;
  }

  function isValidDate(text) {
    if (typeof text !== "string") return false;
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
    if (!match) return false;
    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    if (month < 1 || month > 12) return false;
    const days = [
      31,
      isLeapYear(year) ? 29 : 28,
      31,
      30,
      31,
      30,
      31,
      31,
      30,
      31,
      30,
      31
    ];
    return day >= 1 && day <= days[month - 1];
  }

  function parseAmountCents(raw) {
    if (typeof raw !== "string") return null;
    let text = raw.trim();
    if (text.startsWith("$")) {
      text = text.slice(1);
    }
    if (!/^\d+(\.\d{1,2})?$/.test(text)) return null;
    const parts = text.split(".");
    const dollars = parseInt(parts[0], 10);
    const centsPart = parts.length === 2 ? parts[1].padEnd(2, "0") : "00";
    const total = dollars * 100 + parseInt(centsPart, 10);
    return total > 0 ? total : null;
  }

  function isValidStoredExpense(raw) {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) return false;
    if (!Number.isInteger(raw.id) || raw.id <= 0) return false;
    if (!isValidDate(raw.date)) return false;
    if (!Number.isInteger(raw.amount_cents) || raw.amount_cents <= 0) return false;
    if (CATEGORIES.indexOf(raw.category) === -1) return false;
    if (typeof raw.note !== "string") return false;
    if (normalizeNote(raw.note).length > 30) return false;
    return true;
  }

  function loadExpenses(data) {
    if (!Array.isArray(data)) return [];
    const seen = new Set();
    const result = [];
    data.forEach(function (raw) {
      if (!isValidStoredExpense(raw)) return;
      if (seen.has(raw.id)) return;
      seen.add(raw.id);
      result.push({
        id: raw.id,
        date: raw.date,
        amount_cents: raw.amount_cents,
        category: raw.category,
        note: normalizeNote(raw.note)
      });
    });
    return result;
  }

  function visibleExpenses(expenses, category, sort) {
    const filtered =
      category && category !== "all"
        ? expenses.filter((expense) => expense.category === category)
        : expenses.slice();
    const copy = filtered.slice();
    if (sort === "amount-desc" || sort === "amount-asc") {
      copy.sort(function (a, b) {
        let diff = a.amount_cents - b.amount_cents;
        if (sort === "amount-desc") diff = -diff;
        if (diff !== 0) return diff;
        return a.id - b.id;
      });
    } else {
      copy.sort(function (a, b) {
        let diff = 0;
        if (a.date < b.date) diff = -1;
        else if (a.date > b.date) diff = 1;
        if (sort === "date-desc") diff = -diff;
        if (diff !== 0) return diff;
        return a.id - b.id;
      });
    }
    return copy;
  }

  return {
    CATEGORIES: CATEGORIES,
    formatMoney: formatMoney,
    normalizeNote: normalizeNote,
    categoryLabel: categoryLabel,
    isValidDate: isValidDate,
    parseAmountCents: parseAmountCents,
    loadExpenses: loadExpenses,
    visibleExpenses: visibleExpenses
  };
});
