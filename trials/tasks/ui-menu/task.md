# Accessible action menu UI

This repository is a small static page with a drop-down action menu (`index.html`,
`styles.css`, `menu.js`, `app.js`). The seed toggles the menu on click and records
clicks, but ARIA state, disabled items, keyboard navigation, typeahead, focus management
and outside-click dismissal are missing.

Implement the behaviour below in `menu.js` and `app.js`. Do not modify files under
`tests/`. Existing unit tests (run with `make check`) cover `ITEMS`, `actionStatus` and
`enabledItems`; keep them passing.

## Helpers and DOM

- `menu.js` stays loadable by Node (`module.exports`) and by the browser
  (`window.ActionMenu`).
- `ITEMS` is the ordered list `New`, `Open`, `Save`, `Archive`, `Delete`; `Archive` is
  disabled and the other four are enabled. Each item has `{id, label, disabled}` with ids
  `new`, `open`, `save`, `archive`, `delete`. `actionStatus(label)` returns
  `Last action: <label>`. `enabledItems(items)` returns non-disabled items in order.
- Button `[data-testid="menu-button"]` with text `Actions`, `aria-haspopup="menu"` and
  `aria-expanded` (`"false"` when closed, `"true"` when open).
- Menu `[data-testid="menu"]` with `role="menu"` and `hidden` when closed. Items are
  buttons `[data-testid="menu-item-<id>"]` with `role="menuitem"` and the labels above.
  The disabled `Archive` item has both the `disabled` attribute and
  `aria-disabled="true"`; enabled items do not have `disabled` and are not marked
  `aria-disabled="true"`.
- Status `[data-testid="status"]` starts as `No action yet`.

## Behaviour

- Clicking `menu-button` when closed opens the menu, sets `aria-expanded="true"` and
  focuses the first enabled item. Clicking `menu-button` while open closes the menu
  (`aria-expanded="false"`) and focuses `menu-button`.
- With `menu-button` focused and the menu closed, ArrowDown opens and focuses the first
  enabled item; ArrowUp opens and focuses the last enabled item (`Delete`).
- While the menu is open:
  - ArrowDown / ArrowUp move focus to the next / previous **enabled** item, wrapping at
    the ends and skipping `Archive`.
  - Home focuses the first enabled item; End focuses the last enabled item.
  - Escape closes the menu, focuses `menu-button`, sets `aria-expanded="false"` and does
    not change the status.
  - Enter or Space activates the focused enabled item: sets status to
    `actionStatus(label)`, closes the menu and focuses `menu-button`. (Disabled items
    can never be focused this way.)
  - Typing an ASCII letter or digit (case-insensitive) moves focus to the next enabled
    item in cyclic order whose label starts with that character; if none matches, focus
    stays put. Disabled items are never matched.
- Clicking an enabled item activates it as above. Clicking the disabled `Archive` item
  does nothing (menu stays open, status unchanged). Clicking inside the menu but not on
  an item keeps it open. Clicking outside both the menu and the button closes the menu
  without changing the status.

The page must work when served over `http://127.0.0.1` from a static file server.
