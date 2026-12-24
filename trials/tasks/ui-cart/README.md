# candidate task: ui-cart (UI/browser)

Small static shop page with `pricing.js` (Node/browser UMD logic) and `app.js` (DOM
rendering) implementing cart pricing, promo codes, empty state, accessible remove labels
and localStorage persistence.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `d3a33fcde33465cbe637ddeaae0007e53ca6dfc1`; tree sha256
  `cdf618afc4a91432ee6bd95d89e2fb74474d54b424b64b752a598cd42d849890`)
- Protected files: `protected.sha256` (`tests/run_tests.py`, `tests/test_pricing.js`)
- Hidden acceptance tests: `hidden_tests/test_hidden_ui.py` plus the host-side Playwright
  driver `hidden_tests/ui_checks.mjs` (never mounted in the agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/pricing.js`, `reference/app.js`
- UI capture hook: `hidden_tests/ui_capture.py` runs after each agent run and writes
  `artifacts/ui/cart.png` plus `artifacts/ui/capture-summary.json`

Inside the agent sandbox the Node logic tests are runnable (`make check`); Node 22 is
present because the harness mounts the runner's Node install directory read-only. A real
browser is not available inside the isolated sandbox, so the agent cannot run the
Playwright DOM check itself; the host grader runs it against the staged files and the
capture hook saves the screenshot. See `trials/README.md` for this method-arm limitation.

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id ui-cart
```
