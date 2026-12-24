(function () {
  "use strict";

  const log = window.ExpenseLog;
  const state = { expenses: [], category: "all", sort: "date-desc", nextId: 1 };

  function render() {
    const list = document.querySelector('[data-testid="expense-list"]');
    list.innerHTML = "";
    log.visibleExpenses(state.expenses, state.category, state.sort).forEach(function (expense) {
      const row = document.createElement("li");
      row.className = "expense-row";
      row.dataset.testid = "expense-row";
      row.dataset.id = String(expense.id);
      row.dataset.date = expense.date;
      const date = document.createElement("span");
      date.dataset.testid = "row-date";
      date.textContent = expense.date;
      const category = document.createElement("span");
      category.dataset.testid = "row-category";
      category.textContent = log.categoryLabel(expense.category);
      const note = document.createElement("span");
      note.dataset.testid = "row-note";
      note.textContent = expense.note;
      const amount = document.createElement("span");
      amount.dataset.testid = "row-amount";
      amount.textContent = log.formatMoney(expense.amount_cents);
      row.append(date, category, note, amount);
      list.append(row);
    });
  }

  document.querySelector('[data-testid="expense-form"]').addEventListener("submit", function (event) {
    event.preventDefault();
    const date = document.querySelector('[data-testid="expense-date"]').value.trim();
    const amount = Number(document.querySelector('[data-testid="expense-amount"]').value);
    const category = document.querySelector('[data-testid="expense-category"]').value;
    const note = log.normalizeNote(document.querySelector('[data-testid="expense-note"]').value);
    if (!date || !Number.isFinite(amount)) return;
    state.expenses.push({
      id: state.nextId++,
      date: date,
      amount_cents: Math.round(amount * 100),
      category: category,
      note: note
    });
    render();
  });

  render();
})();
