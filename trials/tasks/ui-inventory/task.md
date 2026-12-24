# Inventory table UI

This repository is a small static inventory page (`index.html`, `styles.css`,
`inventory.js`, `app.js`). The seed renders every item sorted by SKU, but search,
category filtering, column sorting, pagination, empty state, summary and low-stock
marking are missing.

Implement the behaviour below in `inventory.js` and `app.js`. Do not modify files under
`tests/`. Existing unit tests (run with `make check`) cover `formatPriceCents`,
`sortBySku` and `isLowStock`; keep them passing.

## Data and helpers

- Items come from `ITEMS` in `inventory.js` (`sku`, `name`, `category`, `price_cents`,
  `quantity`). `inventory.js` stays loadable by Node (`module.exports`) and by the
  browser (`window.Inventory`).
- Low stock means `quantity <= 3`.
- Display prices with `formatPriceCents(cents)`.

## DOM contract

- Controls: search input `[data-testid="search-input"]`, category select
  `[data-testid="category-select"]` with option values `All`, `Audio`, `Desk`, `Storage`,
  `Accessories`, summary `[data-testid="summary"]`.
- Table `[data-testid="inventory-table"]`, body `[data-testid="inventory-body"]`. Header
  cells are `[data-testid="header-name"]`, `header-sku`, `header-price`, `header-qty`,
  each containing a sort button `[data-testid="sort-name"]`, `sort-sku`, `sort-price`,
  `sort-qty`.
- Body rows are `<tr data-testid="row-<sku>">` in display order, each showing the item's
  name, SKU, formatted price and quantity. Low-stock rows have CSS class `low-stock` and
  contain a badge `[data-testid="low-stock-<sku>"]` with text `Low stock`; other rows
  have neither the class nor the badge.
- Empty state `[data-testid="empty-state"]` has text `No items found` and is visible only
  when zero items match the current filters.
- Pagination: `[data-testid="page-prev"]`, `[data-testid="page-next"]`,
  `[data-testid="page-info"]` with text `Page X of Y`. Page size is 5. `Y` is
  `max(1, ceil(matching_items / 5))`. Prev is disabled on page 1, next is disabled on the
  last page, and both are disabled when there are no matches (page 1 of 1).

## Behaviour

- Default state: sort by `sku` ascending, category `All`, empty search, page 1. The
  active header cell has `aria-sort="ascending"` or `"descending"`; the other three have
  `aria-sort="none"`.
- Search: trimmed, case-insensitive substring match against `name` OR `sku`, combined
  with the category filter using AND. Category `All` disables the category filter; other
  values match `category` exactly.
- Sorting: clicking a sort button for a non-active column makes it active and sorts
  ascending; clicking the active column toggles between ascending and descending. Ties
  on the primary column are always broken by SKU ascending (even in descending order).
  Names and SKUs compare case-insensitively.
- Any search change, category change or sort change resets the page to 1.
- Summary text is `"<n> matching item"` when `n == 1`, otherwise `"<n> matching items"`,
  followed by `", <low> low stock"`, counting all items matching the current filters
  (not just the current page). Example: `4 matching items, 3 low stock`.
- Rendering is synchronous after `input`, `change` and `click` events.

The page must work when served over `http://127.0.0.1` from a static file server.
