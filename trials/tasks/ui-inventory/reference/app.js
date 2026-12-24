(function () {
  "use strict";

  const inventory = window.Inventory;
  const state = {
    search: "",
    category: "All",
    sortColumn: "sku",
    sortDirection: "ascending",
    page: 1
  };

  function render() {
    const view = inventory.buildView(inventory.ITEMS, state);
    state.page = view.page;
    const body = document.querySelector('[data-testid="inventory-body"]');
    body.innerHTML = "";
    view.items.forEach(function (item) {
      const row = document.createElement("tr");
      row.dataset.testid = "row-" + item.sku;
      const low = inventory.isLowStock(item);
      if (low) {
        row.classList.add("low-stock");
      }
      const cells = [
        item.name,
        item.sku,
        inventory.formatPriceCents(item.price_cents),
        String(item.quantity)
      ];
      cells.forEach(function (value) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      });
      const statusCell = document.createElement("td");
      if (low) {
        const badge = document.createElement("span");
        badge.className = "badge";
        badge.dataset.testid = "low-stock-" + item.sku;
        badge.textContent = "Low stock";
        statusCell.append(badge);
      }
      row.append(statusCell);
      body.append(row);
    });
    document.querySelector('[data-testid="summary"]').textContent = view.summary;
    document.querySelector('[data-testid="empty-state"]').hidden = view.matching > 0;
    document.querySelector('[data-testid="page-info"]').textContent =
      "Page " + view.page + " of " + view.totalPages;
    document.querySelector('[data-testid="page-prev"]').disabled = view.page <= 1;
    document.querySelector('[data-testid="page-next"]').disabled = view.page >= view.totalPages;
    inventory.SORT_COLUMNS.forEach(function (column) {
      const header = document.querySelector('[data-testid="header-' + column + '"]');
      header.setAttribute(
        "aria-sort",
        column === state.sortColumn ? state.sortDirection : "none"
      );
    });
  }

  function bindEvents() {
    document.querySelector('[data-testid="search-input"]').addEventListener("input", function (event) {
      state.search = event.target.value;
      state.page = 1;
      render();
    });
    document.querySelector('[data-testid="category-select"]').addEventListener("change", function (event) {
      state.category = event.target.value;
      state.page = 1;
      render();
    });
    inventory.SORT_COLUMNS.forEach(function (column) {
      document
        .querySelector('[data-testid="sort-' + column + '"]')
        .addEventListener("click", function () {
          if (state.sortColumn === column) {
            state.sortDirection =
              state.sortDirection === "ascending" ? "descending" : "ascending";
          } else {
            state.sortColumn = column;
            state.sortDirection = "ascending";
          }
          state.page = 1;
          render();
        });
    });
    document.querySelector('[data-testid="page-prev"]').addEventListener("click", function () {
      if (state.page > 1) {
        state.page -= 1;
        render();
      }
    });
    document.querySelector('[data-testid="page-next"]').addEventListener("click", function () {
      const view = inventory.buildView(inventory.ITEMS, state);
      if (state.page < view.totalPages) {
        state.page += 1;
        render();
      }
    });
  }

  bindEvents();
  render();
})();
