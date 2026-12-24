# Edit-profile modal dialog UI

This repository is a small static profile page with an edit dialog (`index.html`,
`styles.css`, `dialog.js`, `app.js`). The seed can show the dialog and update the page in
memory, but focus management, keyboard handling, validation and persistence are missing.

Implement the behaviour below in `dialog.js` and `app.js`. Do not modify files under
`tests/`. Existing unit tests (run with `make check`) cover `normalizeName`,
`isValidEmail` and `DEFAULTS`; keep them passing.

## Helpers and data

- `dialog.js` stays loadable by Node (`module.exports`) and by the browser
  (`window.ProfileDialog`).
- `DEFAULTS` is `{name: "Ada Lovelace", email: "ada@example.com"}`.
- `normalizeName(text)` trims leading/trailing whitespace (internal whitespace is
  preserved). `isValidEmail(text)` returns true for trimmed strings matching
  `^[^@\s]+@[^@\s]+\.[^@\s]+$` (callers pass trimmed strings).

## DOM contract

- Profile card `[data-testid="profile-card"]` shows the current name in
  `[data-testid="profile-name"]` and email in `[data-testid="profile-email"]`.
- `[data-testid="open-dialog"]` is the button `Edit profile`.
- Hidden initially: backdrop `[data-testid="dialog-backdrop"]`, containing dialog
  `[data-testid="dialog"]` with `role="dialog"`, `aria-modal="true"`, and
  `aria-labelledby` equal to the `id` of `[data-testid="dialog-title"]` (text
  `Edit profile`).
- Inside the dialog: form `[data-testid="dialog-form"]` with name input
  `[data-testid="dialog-name"]`, email input `[data-testid="dialog-email"]`, error
  element `[data-testid="dialog-error"]` (hidden when no error), cancel button
  `[data-testid="dialog-cancel"]` (type button, text `Cancel`) and save button
  `[data-testid="dialog-save"]` (type submit, text `Save`). DOM/tab order is name,
  email, cancel, save.

## Behaviour

- Opening (clicking `open-dialog`) shows the backdrop/dialog, fills the inputs with the
  current saved profile, hides the error, and moves focus to the name input.
- While open, Tab and Shift+Tab stay trapped inside the dialog and cycle through name,
  email, cancel, save in that order, wrapping from save to name on Tab and from name to
  save on Shift+Tab.
- Closing without saving happens when pressing Escape, clicking cancel, or clicking the
  backdrop itself (not the dialog content). All of these leave the saved profile
  unchanged, hide the dialog/backdrop and error, and move focus back to
  `[data-testid="open-dialog"]`.
- Saving happens by clicking save or pressing Enter in the form inputs. Trim name and
  email, then validate in order:
  1. empty name -> error `Name is required`, focus the name input;
  2. name shorter than 2 characters -> error `Name must be at least 2 characters`,
     focus the name input;
  3. invalid email -> error `Invalid email`, focus the email input.
  On error keep the dialog open, keep inputs and show the error. On success hide the
  error, update the profile card to the trimmed values, store `{name, email}` as JSON in
  `localStorage` under key `profile-dialog-v1`, close the dialog and focus
  `open-dialog`.
- On page load read `profile-dialog-v1`: if it parses to an object whose trimmed name is
  at least 2 characters and whose trimmed email passes `isValidEmail`, use those trimmed
  values; otherwise use `DEFAULTS` (invalid JSON, arrays and missing/invalid fields all
  fall back to defaults).

The page must work when served over `http://127.0.0.1` from a static file server.
