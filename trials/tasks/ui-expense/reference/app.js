(function () {
  "use strict";

  const log = window.ExpenseLog;
  const STORAGE_KEY = "expense-log-v1";
  const state = { expenses: [], category: "all", sort: "date-desc", nextId: 1 };

  function loadState() {
    state.expenses = [];
    state.category = "all";
    state.sort = "date-desc";
    state.nextId = 1;
    let raw = null;
    try {
      raw = window.localStorage.getItem(STORAGE_KEY);
    } catch (error) {
      return;
    }
    if (!raw) return;
    let data;
    try {
      data = JSON.parse(raw);
    } catch (error) {
      return;
    }
    state.expenses = log.loadExpenses(data);
    const maxId = state.expenses.reduce(function (maximum, expense) {
      return Math.max(maximum, expense.id);
    }, 0);
    state.nextId = maxId + 1;
  }

  function saveState() {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state.expenses));
    } catch (error) {
      // Storage unavailable; keep working in memory.
    }
  }

  function showError(message) {
    const error = document.querySelector('[data-testid="form-error"]');
    error.textContent = message;
    error.hidden = false;
  }

  function clearError() {
    const error = document.querySelector('[data-testid="form-error"]');
    error.textContent = "";
    error.hidden = true;
  }

  function render() {
    const list = document.querySelector('[data-testid="expense-list"]');
    list.innerHTML = "";
    const visible = log.visibleExpenses(state.expenses, state.category, state.sort);
    visible.forEach(function (expense) {
      const row = document.createElement("li");
      row.className = "expense-row";
      row.dataset.testid = "expense-row";
      row.dataset.id = String(expense.id);
      row.dataset.date = expense.date;
      const date = document.createElement("span");
      date.dataset.testid = "row-date";
      date.textContent = expense.date;
      const category = document.createElement("span");
      category.className = "row-category";
      category.dataset.testid = "row-category";
      category.textContent = log.categoryLabel(expense.category);
      const note = document.createElement("span");
      note.className = "row-note";
      note.dataset.testid = "row-note";
      note.textContent = expense.note;
      const amount = document.createElement("span");
      amount.className = "row-amount";
      amount.dataset.testid = "row-amount";
      amount.textContent = log.formatMoney(expense.amount_cents);
      const remove = document.createElement("button");
      remove.type = "button";
      remove.dataset.testid = "delete-expense";
      remove.textContent = "Delete";
      remove.setAttribute(
        "aria-label",
        "Delete expense on " +
          expense.date +
          " for " +
          log.formatMoney(expense.amount_cents)
      );
      remove.addEventListener("click", function () {
        state.expenses = state.expenses.filter((item) => item.id !== expense.id);
        saveState();
        render();
      });
      row.append(date, category, note, amount, remove);
      list.append(row);
    });

    const count = visible.length;
    document.querySelector('[data-testid="expense-count"]').textContent =
      count + (count === 1 ? " expense" : " expenses");
    const totalCents = visible.reduce(function (sum, expense) {
      return sum + expense.amount_cents;
    }, 0);
    document.querySelector('[data-testid="total-amount"]').textContent =
      log.formatMoney(totalCents);
    document.querySelector('[data-testid="clear-all"]').disabled =
      state.expenses.length === 0;

    const empty = document.querySelector('[data-testid="empty-state"]');
    if (visible.length === 0) {
      empty.textContent =
        state.expenses.length === 0 ? "No expenses yet" : "No matching expenses";
      empty.hidden = false;
    } else {
      empty.hidden = true;
    }
  }

  function submitForm(event) {
    event.preventDefault();
    const dateInput = document.querySelector('[data-testid="expense-date"]');
    const amountInput = document.querySelector('[data-testid="expense-amount"]');
    const categorySelect = document.querySelector('[data-testid="expense-category"]');
    const noteInput = document.querySelector('[data-testid="expense-note"]');

    const date = dateInput.value.trim();
    if (!log.isValidDate(date)) {
      showError("Invalid date");
      return;
    }
    const cents = log.parseAmountCents(amountInput.value);
    if (cents === null) {
      showError("Invalid amount");
      return;
    }
    const note = log.normalizeNote(noteInput.value);
    if (note.length > 30) {
      showError("Note is too long");
      return;
    }
    const category = categorySelect.value;
    const loweredNote = note.toLowerCase();
    const duplicate = state.expenses.some(function (expense) {
      return (
        expense.date === date &&
        expense.amount_cents === cents &&
        expense.category === category &&
        expense.note.toLowerCase() === loweredNote
      );
    });
    if (duplicate) {
      showError("Expense already exists");
      return;
    }
    clearError();
    state.expenses.push({
      id: state.nextId,
      date: date,
      amount_cents: cents,
      category: category,
      note: note
    });
    state.nextId += 1;
    amountInput.value = "";
    noteInput.value = "";
    categorySelect.value = "food";
    saveState();
    render();
  }

  document.querySelector('[data-testid="expense-form"]').addEventListener("submit", submitForm);
  document.querySelector('[data-testid="category-filter"]').addEventListener("change", function (event) {
    state.category = event.target.value;
    render();
  });
  document.querySelector('[data-testid="sort-select"]').addEventListener("change", function (event) {
    state.sort = event.target.value;
    render();
  });
  document.querySelector('[data-testid="clear-all"]').addEventListener("click", function () {
    state.expenses = [];
    saveState();
    render();
  });

  loadState();
  render();
})();
