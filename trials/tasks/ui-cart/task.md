# Shop cart UI

This repository is a small static shop page (`index.html`, `styles.css`, `pricing.js`,
`app.js`). The product catalogue renders and basic add-to-cart rows work, but pricing
rules, promo codes, empty state, accessibility labels and persistence are incomplete.

Implement the behaviour below in `pricing.js` and `app.js`. Do not modify files under
`tests/`. Existing unit tests (run with `make check`) cover `formatMoney` and
`lineTotalCents`; keep them passing.

## Data and helpers

- Products come from `PRODUCTS` in `pricing.js` (`sku`, `name`, `price_cents`). All money
  is integer cents; use `formatMoney(cents)` for every displayed amount.
- `pricing.js` stays loadable by Node (`module.exports`) and by the browser
  (`window.ShopPricing`).

## DOM contract

- Catalogue list `[data-testid="product-list"]`: one item per product containing its name,
  formatted price, and a button `[data-testid="add-<sku>"]`.
- Cart list `[data-testid="cart-items"]`: one row `[data-testid="cart-row-<sku>"]` per
  product with quantity > 0, in catalogue order. Each row shows the name, quantity in
  `[data-testid="qty-<sku>"]`, line total in `[data-testid="line-total-<sku>"]`, an
  increment button `[data-testid="inc-<sku>"]` labeled `+`, a decrement button
  `[data-testid="dec-<sku>"]` labeled `-`, and a remove button
  `[data-testid="remove-<sku>"]` whose accessible name (`aria-label` or text) is exactly
  `Remove <name>`.
- Adding a product increments its quantity by 1. Increment adds 1. Decrement subtracts
  1; when a quantity reaches 0 the row disappears. Remove deletes that line.
- Empty state: `[data-testid="empty-cart"]` has text `Your cart is empty` and is visible
  only when the cart is empty. `[data-testid="cart-items"]` is visible only when the cart
  is non-empty. When empty, all five totals below show `$0.00`.
- Promo controls: input `[data-testid="promo-input"]`, button
  `[data-testid="apply-promo"]`, status label `[data-testid="promo-applied"]`, and error
  `[data-testid="promo-error"]`.
  - Codes are trimmed and matched case-insensitively; the status label shows the
    canonical uppercase code as `Promo: SAVE10` or `Promo: FREESHIP` and is hidden when
    no promo is applied.
  - `SAVE10` gives 10% off the subtotal, rounded half-up to the nearest cent.
    `FREESHIP` gives free shipping.
  - Only one promo applies at a time; a valid code replaces the previous one.
  - Applying an empty/whitespace string or an unknown code shows `Unknown promo code` in
    `[data-testid="promo-error"]` and leaves the previous promo and all totals unchanged.
    The error stays visible until the next apply, which hides it when valid.
- Totals elements show `formatMoney` output: `[data-testid="subtotal"]`,
  `[data-testid="discount"]` (positive amount, `$0.00` when none),
  `[data-testid="tax"]`, `[data-testid="shipping"]`, `[data-testid="total"]`.
- Pricing:
  - `subtotal` = sum of `quantity * price_cents`.
  - `discount` = `SAVE10` ? round half-up of `subtotal * 10%` : 0.
  - `discountedSubtotal = subtotal - discount`.
  - `tax` = round half-up of `discountedSubtotal * 8.25%`.
  - `shipping` = `699` cents unless the cart is empty, `FREESHIP` is applied, or
    `discountedSubtotal >= 5000` cents, in which case `0`.
  - `total = discountedSubtotal + tax + shipping`.
- Persistence: save state in `localStorage` under key `shop-ui-cart-v1` as JSON
  `{"quantities": {"<sku>": <integer quantity>}, "promo": "SAVE10" | "FREESHIP" | null}`.
  Save after every cart or promo change. On page load restore it: ignore invalid JSON or
  non-object values (start empty), ignore skus not in `PRODUCTS` and quantities that are
  not positive integers, and ignore unknown promos (treat as `null`).

The page must work when served over `http://127.0.0.1` from a static file server.
