(function () {
  "use strict";

  const pricing = window.ShopPricing;
  const STORAGE_KEY = "shop-ui-cart-v1";
  const state = { quantities: {}, promo: null };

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

  function loadState() {
    state.quantities = {};
    state.promo = null;
    let raw = null;
    try {
      raw = window.localStorage.getItem(STORAGE_KEY);
    } catch (error) {
      return;
    }
    if (!raw) {
      return;
    }
    let data;
    try {
      data = JSON.parse(raw);
    } catch (error) {
      return;
    }
    if (!data || typeof data !== "object" || Array.isArray(data)) {
      return;
    }
    if (data.quantities && typeof data.quantities === "object" && !Array.isArray(data.quantities)) {
      pricing.PRODUCTS.forEach(function (product) {
        const quantity = data.quantities[product.sku];
        if (Number.isInteger(quantity) && quantity > 0) {
          state.quantities[product.sku] = quantity;
        }
      });
    }
    state.promo = pricing.normalizePromo(data.promo);
  }

  function saveState() {
    try {
      window.localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ quantities: state.quantities, promo: state.promo })
      );
    } catch (error) {
      // Storage may be unavailable; the page still works in memory.
    }
  }

  function mutate(sku, delta) {
    const next = (state.quantities[sku] || 0) + delta;
    if (next > 0) {
      state.quantities[sku] = next;
    } else {
      delete state.quantities[sku];
    }
    saveState();
    render();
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
        mutate(product.sku, 1);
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
        mutate(line.sku, -1);
      });
      const inc = document.createElement("button");
      inc.type = "button";
      inc.dataset.testid = "inc-" + line.sku;
      inc.textContent = "+";
      inc.addEventListener("click", function () {
        mutate(line.sku, 1);
      });
      const remove = document.createElement("button");
      remove.type = "button";
      remove.dataset.testid = "remove-" + line.sku;
      remove.textContent = "Remove";
      remove.setAttribute("aria-label", "Remove " + line.name);
      remove.addEventListener("click", function () {
        delete state.quantities[line.sku];
        saveState();
        render();
      });
      controls.append(dec, inc, remove);
      item.append(meta, lineTotal, controls);
      list.append(item);
    });
    document.querySelector('[data-testid="empty-cart"]').hidden = lines.length > 0;
    list.hidden = lines.length === 0;
  }

  function renderPromo() {
    const applied = document.querySelector('[data-testid="promo-applied"]');
    applied.textContent = state.promo ? "Promo: " + state.promo : "";
    applied.hidden = !state.promo;
  }

  function render() {
    renderCart();
    renderPromo();
    const totals = pricing.computeTotals(cartLines(), state.promo);
    document.querySelector('[data-testid="subtotal"]').textContent = pricing.formatMoney(totals.subtotal);
    document.querySelector('[data-testid="discount"]').textContent = pricing.formatMoney(totals.discount);
    document.querySelector('[data-testid="tax"]').textContent = pricing.formatMoney(totals.tax);
    document.querySelector('[data-testid="shipping"]').textContent = pricing.formatMoney(totals.shipping);
    document.querySelector('[data-testid="total"]').textContent = pricing.formatMoney(totals.total);
  }

  function applyPromo() {
    const input = document.querySelector('[data-testid="promo-input"]');
    const error = document.querySelector('[data-testid="promo-error"]');
    const code = pricing.normalizePromo(input.value);
    if (!code) {
      error.textContent = "Unknown promo code";
      error.hidden = false;
      return;
    }
    state.promo = code;
    error.textContent = "";
    error.hidden = true;
    saveState();
    render();
  }

  document.querySelector('[data-testid="apply-promo"]').addEventListener("click", applyPromo);
  loadState();
  renderProducts();
  render();
})();
