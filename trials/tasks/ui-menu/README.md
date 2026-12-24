# candidate task: ui-menu (UI/browser)

Small static page with an accessible action menu implementing ARIA state, keyboard
navigation (ArrowUp/Down/Home/End/Escape/Enter/Space), typeahead, disabled-item
skipping, outside-click dismissal and focus restoration.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `4f80f65eafd5f8919e45b496435ae7cbc208cc71`; tree sha256
  `6d76846331927b808a6890c2a3bcbe6747e58c875f12cf414cde1c7bc72b55cb`)
- Protected files: `protected.sha256` (`tests/run_tests.py`, `tests/test_menu.js`)
- Hidden acceptance tests: `hidden_tests/test_hidden_menu.py` plus the host-side
  Playwright driver `hidden_tests/ui_checks.mjs` (never mounted in the agent sandbox)
- Reference solution (grader self-tests only, never mounted): `reference/app.js`
- UI capture hook: `hidden_tests/ui_capture.py` writes `artifacts/ui/menu.png` and
  `artifacts/ui/capture-summary.json` after each agent run

Inside the agent sandbox the Node logic tests are runnable (`make check`); the browser
assertions run only on the host grader. See `trials/README.md`.

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id ui-menu
```
