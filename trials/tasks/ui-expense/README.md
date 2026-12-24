# candidate task: ui-expense (UI/browser)

Small static expense tracker with `expense.js` (Node/browser UMD logic) and `app.js`
(DOM rendering) implementing date/amount/note validation, duplicate detection, sorting,
category filtering, totals, deletion, clear-all and localStorage persistence.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `3edb58b72b60f956891e8d09b95fb51f2fc2b545`; tree sha256
  `00d7e39ffbe5cd8aa007002ea15e3d4be74dd1ea024dcbdf46a015a9010e7c66`)
- Protected files: `protected.sha256` (`tests/run_tests.py`, `tests/test_expense.js`)
- Hidden acceptance tests: `hidden_tests/test_hidden_expense.py` plus the host-side
  Playwright driver `hidden_tests/ui_checks.mjs` (never mounted in the agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/expense.js`, `reference/app.js`
- UI capture hook: `hidden_tests/ui_capture.py` writes `artifacts/ui/expenses.png` and
  `artifacts/ui/capture-summary.json` after each agent run

Inside the agent sandbox the Node logic tests are runnable (`make check`); the browser
assertions run only on the host grader. See `trials/README.md`.

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id ui-expense
```
