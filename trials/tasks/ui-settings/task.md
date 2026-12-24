# Settings form UI

This repository is a small static settings form (`index.html`, `styles.css`,
`settings.js`, `app.js`). The seed shows defaults but has no validation, dirty tracking,
reset, save status or persistence.

Implement the behaviour below in `settings.js` and `app.js`. Do not modify files under
`tests/`. Existing unit tests (run with `make check`) cover `DEFAULTS`,
`normalizeName` and `isValidEmail`; keep them passing.

## Helpers and data

- `settings.js` stays loadable by Node (`module.exports`) and by the browser
  (`window.SettingsForm`).
- `DEFAULTS` is `{name: "Ada Lovelace", email: "ada@example.com", theme: "system",
  fontSize: 16, notifications: true}`.
- `normalizeName(text)` trims and collapses every run of whitespace to one space.
  `isValidEmail(text)` returns true for strings matching `^[^@\s]+@[^@\s]+\.[^@\s]+$`
  (callers pass trimmed text).
- A settings object has string `name`, string `email`, `theme` in
  `light`/`dark`/`system`, integer `fontSize` 12..24, and boolean `notifications`.

## DOM contract

- Form `[data-testid="settings-form"]` with:
  - `[data-testid="settings-name"]` (text input), error `[data-testid="error-name"]`;
  - `[data-testid="settings-email"]` (text input), error `[data-testid="error-email"]`;
  - `[data-testid="settings-theme"]` (select with values `light`, `dark`, `system`);
  - `[data-testid="settings-font-size"]` (text input), error
    `[data-testid="error-font-size"]`;
  - `[data-testid="settings-notifications"]` (checkbox);
  - submit button `[data-testid="save-settings"]`, button
    `[data-testid="reset-changes"]`, dirty indicator `[data-testid="dirty"]` (text
    `Unsaved changes`) and saved indicator `[data-testid="save-status"]` (text `Saved`).
- Error elements, the dirty indicator and the saved indicator are hidden when inactive;
  all error elements start hidden.

## Behaviour

- On load, read `localStorage` key `settings-v1` and build the saved settings by
  starting from `DEFAULTS` and accepting each field independently when valid:
  - `name`: string whose `normalizeName` value has length 1..40 -> that normalized
    value; otherwise the default;
  - `email`: string whose trimmed value passes `isValidEmail` -> trimmed value;
    otherwise the default;
  - `theme`: string whose trimmed, lowercased value is `light`, `dark` or `system` ->
    that lowercased value; otherwise the default;
  - `fontSize`: an integer number in 12..24, or a string of digits (trimmed) whose
    integer value is in 12..24 -> that integer; otherwise the default;
  - `notifications`: a boolean -> that boolean; otherwise the default.
  Invalid JSON, arrays and non-objects make every field fall back to defaults. Loading
  does not write to storage. Prefill the form controls from the saved settings (font
  size input contains the decimal number as text; checkbox reflects the boolean).
- Dirty tracking: the dirty indicator is visible exactly when the normalized form values
  differ from the saved settings, where normalized form values are: `normalizeName(name
  input)`, trimmed email input, selected theme, trimmed font-size input compared to
  `String(saved.fontSize)`, and the checkbox state. Recompute it on every `input` or
  `change` in the form. Any `input`/`change` also hides the saved indicator.
- Reset changes button: sets all form controls back to the saved settings (not
  `DEFAULTS`), hides all errors, the dirty indicator and the saved indicator. It does
  not save.
- Saving (clicking save or pressing Enter in a text input) validates every field and
  shows the error elements for all invalid fields at once:
  - name: empty after `normalizeName` -> `Name is required`; longer than 40 -> `Name is
    too long`;
  - email: trimmed value fails `isValidEmail` -> `Email is invalid`;
  - font size: trimmed value must be digits only with integer value 12..24 -> otherwise
    `Font size must be an integer from 12 to 24`.
  Valid fields hide their error. If anything is invalid, hide the saved indicator,
  update dirty tracking, focus the first invalid control in the order name, email, font
  size, and do not save. If everything is valid, hide all errors, save the normalized
  settings (`name` normalized, `email` trimmed, theme, integer `fontSize`, boolean
  `notifications`), write them as JSON to `localStorage` under `settings-v1`, update the
  form controls to the normalized values, hide the dirty indicator and show the saved
  indicator.

The page must work when served over `http://127.0.0.1` from a static file server.
