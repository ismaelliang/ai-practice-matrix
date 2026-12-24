(function () {
  "use strict";

  const pricing = window.ShopPricing;
  const state = { quantities: {}, promo: null };

  function productBySku(sku) {
    return pricing.PRODUCTS.find(function (product) {
      return product.sku === sku;
    });
  }

  function cartLines() {
    return pricing.PRODUCTS.filter(function (product) {
      return (state.quantities[product.sku] || 0) > 0;
    }).map(function (product) {
      return {
        sku: product.sku,
        name: product.name,
        unitPriceCents: product.price_cents,
        quantity: state.quantities[product.sku]
      };
    });
  }

  function renderProducts() {
    const list = document.querySelector('[data-testid="product-list"]');
    list.innerHTML = "";
    pricing.PRODUCTS.forEach(function (product) {
      const item = document.createElement("li");
      item.className = "product-row";
      item.dataset.testid = "product-" + product.sku;
      const meta = document.createElement("div");
      meta.className = "product-meta";
      const name = document.createElement("span");
      name.textContent = product.name;
      const price = document.createElement("span");
      price.className = "price";
      price.textContent = pricing.formatMoney(product.price_cents);
      meta.append(name, price);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "primary";
      button.dataset.testid = "add-" + product.sku;
      button.textContent = "Add to cart";
      button.addEventListener("click", function () {
        state.quantities[product.sku] = (state.quantities[product.sku] || 0) + 1;
        render();
      });
      item.append(meta, button);
      list.append(item);
    });
  }

  function renderCart() {
    const list = document.querySelector('[data-testid="cart-items"]');
    list.innerHTML = "";
    const lines = cartLines();
    lines.forEach(function (line) {
      const item = document.createElement("li");
      item.className = "cart-row";
      item.dataset.testid = "cart-row-" + line.sku;
      const meta = document.createElement("div");
      meta.className = "cart-meta";
      const name = document.createElement("span");
      name.textContent = line.name;
      const qty = document.createElement("span");
      qty.dataset.testid = "qty-" + line.sku;
      qty.textContent = String(line.quantity);
      meta.append(name, qty);
      const controls = document.createElement("div");
      controls.className = "cart-controls";
      const lineTotal = document.createElement("span");
      lineTotal.className = "line-total";
      lineTotal.dataset.testid = "line-total-" + line.sku;
      lineTotal.textContent = pricing.formatMoney(
        pricing.lineTotalCents(line.quantity, line.unitPriceCents)
      );
      const dec = document.createElement("button");
      dec.type = "button";
      dec.dataset.testid = "dec-" + line.sku;
      dec.textContent = "-";
      dec.addEventListener("click", function () {
        state.quantities[line.sku] = (state.quantities[line.sku] || 0) - 1;
        if (state.quantities[line.sku] <= 0) {
          delete state.quantities[line.sku];
        }
        render();
      });
      const inc = document.createElement("button");
      inc.type = "button";
      inc.dataset.testid = "inc-" + line.sku;
      inc.textContent = "+";
      inc.addEventListener("click", function () {
        state.quantities[line.sku] = (state.quantities[line.sku] || 0) + 1;
        render();
      });
      const remove = document.createElement("button");
      remove.type = "button";
      remove.dataset.testid = "remove-" + line.sku;
      remove.textContent = "Remove";
      remove.addEventListener("click", function () {
        delete state.quantities[line.sku];
        render();
      });
      controls.append(dec, inc, remove);
      item.append(meta, lineTotal, controls);
      list.append(item);
    });
  }

  function render() {
    renderCart();
    const totals = pricing.computeTotals(cartLines(), state.promo);
    document.querySelector('[data-testid="subtotal"]').textContent = pricing.formatMoney(totals.subtotal);
    document.querySelector('[data-testid="discount"]').textContent = pricing.formatMoney(totals.discount);
    document.querySelector('[data-testid="tax"]').textContent = pricing.formatMoney(totals.tax);
    document.querySelector('[data-testid="shipping"]').textContent = pricing.formatMoney(totals.shipping);
    document.querySelector('[data-testid="total"]').textContent = pricing.formatMoney(totals.total);
  }

  renderProducts();
  render();
})();
