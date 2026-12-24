# Expense log UI

This repository is a small static expense tracker (`index.html`, `styles.css`,
`expense.js`, `app.js`). The seed only renders a basic in-memory list; validation,
sorting, filtering, totals, deletion, clear-all and persistence are missing or
incomplete.

Implement the behaviour below in `expense.js` and `app.js`. Do not modify files under
`tests/`. Existing unit tests (run with `make check`) cover `formatMoney` and
`normalizeNote`; keep them passing.

## Helpers and data model

- `expense.js` stays loadable by Node (`module.exports`) and by the browser
  (`window.ExpenseLog`).
- Categories are `food`, `transport`, `books`, `other`; display labels are `Food`,
  `Transport`, `Books`, `Other`.
- An expense is `{id, date, amount_cents, category, note}`: `id` is a positive integer,
  `date` is a valid `YYYY-MM-DD` string, `amount_cents` is a positive integer,
  `category` is one of the four category values, and `note` is a normalized string.
- `normalizeNote(text)` trims and collapses every run of whitespace to one space (empty
  stays empty). `formatMoney(cents)` renders integer cents as `$` with thousands commas
  and two decimals (for example `123456` -> `$1,234.56`, `0` -> `$0.00`).
- New expense id is `max(existing ids, 0) + 1`.

## DOM contract

- Form `[data-testid="expense-form"]` with date input `[data-testid="expense-date"]`,
  amount input `[data-testid="expense-amount"]`, category select
  `[data-testid="expense-category"]` (options `food`, `transport`, `books`, `other`;
  default `food`), note input `[data-testid="expense-note"]`, submit button
  `[data-testid="add-expense"]`, and error element `[data-testid="form-error"]` (hidden
  when there is no error).
- List `[data-testid="expense-list"]` with one row per visible expense:
  `<li data-testid="expense-row" data-id="<id>" data-date="<date>">` containing:
  - `[data-testid="row-date"]` with the date,
  - `[data-testid="row-category"]` with the display label (`Food`, etc.),
  - `[data-testid="row-note"]` with the normalized note (may be empty),
  - `[data-testid="row-amount"]` with `formatMoney(amount_cents)`,
  - delete button `[data-testid="delete-expense"]` with text `Delete` and accessible
    name `Delete expense on <date> for <formatted amount>` (`aria-label`, for example
    `Delete expense on 2026-01-05 for $12.50`).
- Controls: category filter `[data-testid="category-filter"]` (options `all`, `food`,
  `transport`, `books`, `other`; default `all`), sort select `[data-testid="sort-select"]`
  (options `date-desc`, `date-asc`, `amount-desc`, `amount-asc`; default `date-desc`),
  summary `[data-testid="expense-count"]` with text `<n> expense` when `n == 1` or
  `<n> expenses` otherwise (count of visible/filtered expenses),
  `[data-testid="total-amount"]` with `formatMoney` of the visible expenses' total cents,
  clear-all button `[data-testid="clear-all"]` (disabled when there are no expenses at
  all), and `[data-testid="empty-state"]`.
- Empty state is visible exactly when no rows are visible. Its text is
  `No expenses yet` when there are no expenses at all and `No matching expenses` when
  expenses exist but the category filter hides them.

## Behaviour

- Submitting the form (click or Enter in an input) validates in this order:
  1. **date**: after trimming, must match `^\d{4}-\d{2}-\d{2}$` and be a real Gregorian
     calendar date (leap years are divisible by 4, except centuries not divisible by
     400). Invalid -> error `Invalid date`.
  2. **amount**: trim; an optional single leading `$` is allowed; otherwise it must
     match `^\d+(\.\d{1,2})?$` with no spaces; convert to integer cents from the decimal
     string (`1.2` -> 120, `01.50` -> 150, `.50` and `1.` are invalid); cents must be
     greater than zero. Invalid -> error `Invalid amount`.
  3. **note**: normalize; longer than 30 characters -> error `Note is too long`
     (empty is allowed).
  4. **duplicate**: an existing expense with the same date, amount_cents, category and
     case-insensitive normalized note -> error `Expense already exists`.
  On error show `[data-testid="form-error"]` with that exact text, keep all input values,
  and add nothing. On success hide the error, append the expense with
  `done`-free fields above, keep the date input value, clear the amount and note inputs,
  reset category to `food`, save and re-render.
- Delete removes the row, saves and re-renders. Clear-all removes every expense (when
  enabled), saves and re-renders.
- Visible rows = filter by category (`all` keeps everything, otherwise exact category),
  then sort:
  - `date-desc`: date descending, ties by id ascending;
  - `date-asc`: date ascending, ties by id ascending;
  - `amount-desc`: amount_cents descending, ties by id ascending;
  - `amount-asc`: amount_cents ascending, ties by id ascending.
- Persistence: save the ordered expense array as JSON in `localStorage` under key
  `expense-log-v1` after every add/delete/clear. On load, ignore invalid JSON or a
  non-array value (start empty); for array entries, ignore non-objects and entries whose
  `id` is not a positive integer, whose `date` is not a valid date string as defined
  above, whose `amount_cents` is not a positive integer (booleans rejected), whose
  `category` is not one of the four values, whose `note` is not a string, or whose
  normalized note is longer than 30 characters. Ignore later entries with a duplicate
  `id` (first valid entry wins). Valid loaded entries keep their id, date, amount,
  category and normalized note.

The page must work when served over `http://127.0.0.1` from a static file server.
