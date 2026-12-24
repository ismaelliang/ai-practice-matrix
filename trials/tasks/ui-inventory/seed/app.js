(function () {
  "use strict";

  const inventory = window.Inventory;

  function render() {
    const body = document.querySelector('[data-testid="inventory-body"]');
    body.innerHTML = "";
    const items = inventory.visibleItems(inventory.ITEMS, {});
    items.forEach(function (item) {
      const row = document.createElement("tr");
      row.dataset.testid = "row-" + item.sku;
      const cells = [item.name, item.sku, inventory.formatPriceCents(item.price_cents), String(item.quantity)];
      cells.forEach(function (value) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      });
      body.append(row);
    });
    document.querySelector('[data-testid="summary"]').textContent =
      items.length + " items";
  }

  render();
})();
