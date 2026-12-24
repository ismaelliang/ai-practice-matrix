# candidate task: ui-inventory (UI/browser)

Small static inventory table with `inventory.js` (Node/browser UMD logic) and `app.js`
(DOM rendering) implementing search, category filter, sortable columns with ARIA sort
state, pagination, summary counts, empty state and low-stock marking.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `a1219bd9993f45caf30246a8abfc013fff387272`; tree sha256
  `265e3b1af44b988478844ceb45841a990096ff4f87faf5bcb9f8d005de34da26`)
- Protected files: `protected.sha256` (`tests/run_tests.py`, `tests/test_inventory.js`)
- Hidden acceptance tests: `hidden_tests/test_hidden_inventory.py` plus the host-side
  Playwright driver `hidden_tests/ui_checks.mjs` (never mounted in the agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/inventory.js`, `reference/app.js`
- UI capture hook: `hidden_tests/ui_capture.py` writes `artifacts/ui/inventory.png` and
  `artifacts/ui/capture-summary.json` after each agent run

Inside the agent sandbox the Node logic tests are runnable (`make check`); a real browser
is not available in the isolated sandbox, so only the host grader runs the Playwright DOM
assertions and the capture hook saves the screenshot. See `trials/README.md`.

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id ui-inventory
```
