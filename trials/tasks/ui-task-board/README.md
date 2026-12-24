# candidate task: ui-task-board (UI/browser)

Small static task board with `board.js` (Node/browser UMD logic) and `app.js` (DOM
rendering) implementing form validation, duplicate detection, completion toggles,
filters, sorting, counters, clear-completed, empty states and localStorage persistence.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `dea90fb365bbb21fb4e3de63b340cc2705418680`; tree sha256
  `bbd224933d07845ffc9e980ee7109367c5aae42bb60e7ce9806fe382ae0681fa`)
- Protected files: `protected.sha256` (`tests/run_tests.py`, `tests/test_board.js`)
- Hidden acceptance tests: `hidden_tests/test_hidden_board.py` plus the host-side
  Playwright driver `hidden_tests/ui_checks.mjs` (never mounted in the agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/board.js`, `reference/app.js`
- UI capture hook: `hidden_tests/ui_capture.py` writes `artifacts/ui/board.png` and
  `artifacts/ui/capture-summary.json` after each agent run

Inside the agent sandbox the Node logic tests are runnable (`make check`); the browser
assertions run only on the host grader. See `trials/README.md`.

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id ui-task-board
```
