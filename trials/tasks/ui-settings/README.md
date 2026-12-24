# candidate task: ui-settings (UI/browser)

Small static settings form with `settings.js` (Node/browser UMD helpers) and `app.js`
(DOM rendering) implementing per-field validation, dirty tracking, reset changes, save
status and per-field lenient localStorage loading.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `81db388cc2c52b25472fe82fe4d3d2695d5e22d0`; tree sha256
  `b61024f6fea731d4698158a29b706ee470bf6c1a67dc6eac970259c33a3cd9b4`)
- Protected files: `protected.sha256` (`tests/run_tests.py`, `tests/test_settings.js`)
- Hidden acceptance tests: `hidden_tests/test_hidden_settings.py` plus the host-side
  Playwright driver `hidden_tests/ui_checks.mjs` (never mounted in the agent sandbox)
- Reference solution (grader self-tests only, never mounted): `reference/app.js`
- UI capture hook: `hidden_tests/ui_capture.py` writes `artifacts/ui/settings.png` and
  `artifacts/ui/capture-summary.json` after each agent run

Inside the agent sandbox the Node logic tests are runnable (`make check`); the browser
assertions run only on the host grader. See `trials/README.md`.

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id ui-settings
```
