# candidate task: ui-modal-dialog (UI/browser)

Small static profile page with an edit modal dialog implementing focus management,
keyboard focus trap, Escape/cancel/backdrop dismissal, form validation, localStorage
persistence and ARIA dialog attributes.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `ddfb5ad045bf96dd66bc4948ab25ae79152d98ad`; tree sha256
  `c733bafffc8f18a13dc4b1a0a930db0b696636eabd64b7e19565943d799cf1ab`)
- Protected files: `protected.sha256` (`tests/run_tests.py`, `tests/test_dialog.js`)
- Hidden acceptance tests: `hidden_tests/test_hidden_dialog.py` plus the host-side
  Playwright driver `hidden_tests/ui_checks.mjs` (never mounted in the agent sandbox)
- Reference solution (grader self-tests only, never mounted): `reference/app.js`
- UI capture hook: `hidden_tests/ui_capture.py` writes `artifacts/ui/modal.png` and
  `artifacts/ui/capture-summary.json` after each agent run

Inside the agent sandbox the Node logic tests are runnable (`make check`); the browser
assertions run only on the host grader. See `trials/README.md`.

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id ui-modal-dialog
```
