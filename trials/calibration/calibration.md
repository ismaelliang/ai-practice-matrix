# Baseline calibration pilot

Generated: 2026-12-24T10:32:29.315286+00:00

Baseline-only calibration of the candidate trial tasks, run through the real isolated harness (`trials/harness/run_trial.py`) with the harness defaults. Only the selected tasks proceed to PR-8; this is not a method trial.

## Protocol

- Arm: `baseline`; runs per candidate: 3
- Model requested: `deepseek-flash` (reported init: `deepseek-flash`)
- Effort: `high`; tools: `Bash, Edit, Read, Write`
- Timeout: 240 s; max budget: $2.0 per run; permission mode: `bypassPermissions`
- Isolation on all runs: True; config consistent across runs: True
- Band: [0.20, 0.80] inclusive; selection rule: select at most one UI/browser task; among eligible UI candidates pick the rate closest to 0.5, tie-break task id ascending

## Candidate results

| candidate | kind | runs | valid | verified | pass rate | 95% CI (Wilson) | in band | status | reason |
|---|---|---|---|---|---|---|---|---|---|
| cron-expr | python_stdlib | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| ignore-rules | python_stdlib | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| json-patch | python_stdlib | 3 | 3 | 2 | 0.6667 | 0.2077-0.9385 | True | selected | selected: baseline pass rate 0.6667 (2/3 valid) within [0.20, 0.80] |
| markdown-lite | python_stdlib | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| python-bundle | python_stdlib | 1 | 1 | 0 | 0.0000 | 0.0-0.7935 | False | rejected | invalid calibration: 1 valid baseline run(s) of 3 required (attrition recorded) |
| python-bundle-lite | python_stdlib | 3 | 3 | 2 | 0.6667 | 0.2077-0.9385 | True | selected | selected: baseline pass rate 0.6667 (2/3 valid) within [0.20, 0.80] |
| rate-limit | python_stdlib | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| slots | python_stdlib | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| udiff | python_stdlib | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| ui-cart | ui_browser | 3 | 3 | 2 | 0.6667 | 0.2077-0.9385 | True | selected | selected: baseline pass rate 0.6667 (2/3 valid) within [0.20, 0.80] |
| ui-expense | ui_browser | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| ui-inventory | ui_browser | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| ui-menu | ui_browser | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| ui-modal-dialog | ui_browser | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| ui-settings | ui_browser | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |
| ui-task-board | ui_browser | 3 | 3 | 3 | 1.0000 | 0.4385-1.0 | False | rejected | ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound |

## Runs

| run | candidate | verdict | valid | hidden | existing | protected | diff | verify cmds | turns | wall s | cost USD | UI files |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cal-19 | cron-expr | VERIFIED | True | True | True | True | True | 3 | 8 | 24.064 | 0.18449679999999996 | - |
| cal-20 | cron-expr | VERIFIED | True | True | True | True | True | 2 | 5 | 23.869 | 0.156596 | - |
| cal-21 | cron-expr | VERIFIED | True | True | True | True | True | 3 | 8 | 19.057 | 0.143416 | - |
| cal-16 | ignore-rules | VERIFIED | True | True | True | True | True | 6 | 12 | 53.303 | 0.3738856 | - |
| cal-17 | ignore-rules | VERIFIED | True | True | True | True | True | 2 | 7 | 28.279 | 0.193484 | - |
| cal-18 | ignore-rules | VERIFIED | True | True | True | True | True | 5 | 8 | 46.11 | 0.30950400000000006 | - |
| cal-40 | json-patch | VERIFIED | True | True | True | True | True | 2 | 6 | 17.257 | 0.1271656 | - |
| cal-41 | json-patch | NOT VERIFIED | True | False | True | True | True | 2 | 6 | 20.867 | 0.1446576 | - |
| cal-42 | json-patch | VERIFIED | True | True | True | True | True | 1 | 4 | 22.274 | 0.1589912 | - |
| cal-25 | markdown-lite | VERIFIED | True | True | True | True | True | 3 | 8 | 112.841 | 0.6939447999999999 | - |
| cal-26 | markdown-lite | VERIFIED | True | True | True | True | True | 2 | 7 | 67.521 | 0.45265599999999995 | - |
| cal-27 | markdown-lite | VERIFIED | True | True | True | True | True | 2 | 7 | 100.987 | 0.622076 | - |
| cal-46 | python-bundle | NOT VERIFIED | True | False | True | True | True | 7 | 20 | 231.235 | 1.3066848 | - |
| cal-53 | python-bundle-lite | NOT VERIFIED | True | False | True | True | True | 7 | 12 | 56.511 | 0.40129519999999996 | - |
| cal-54 | python-bundle-lite | VERIFIED | True | True | True | True | True | 3 | 8 | 77.346 | 0.4974624 | - |
| cal-55 | python-bundle-lite | VERIFIED | True | True | True | True | True | 1 | 7 | 54.9 | 0.34893679999999994 | - |
| cal-04 | rate-limit | VERIFIED | True | True | True | True | True | 1 | 6 | 8.278 | 0.07189759999999999 | - |
| cal-05 | rate-limit | VERIFIED | True | True | True | True | True | 1 | 4 | 6.466 | 0.0602264 | - |
| cal-06 | rate-limit | VERIFIED | True | True | True | True | True | 1 | 6 | 8.249 | 0.0694576 | - |
| cal-07 | slots | VERIFIED | True | True | True | True | True | 1 | 3 | 5.651 | 0.052476 | - |
| cal-08 | slots | VERIFIED | True | True | True | True | True | 1 | 3 | 7.046 | 0.055720799999999994 | - |
| cal-09 | slots | VERIFIED | True | True | True | True | True | 2 | 5 | 8.248 | 0.0676944 | - |
| cal-22 | udiff | VERIFIED | True | True | True | True | True | 1 | 5 | 10.648 | 0.085372 | - |
| cal-23 | udiff | VERIFIED | True | True | True | True | True | 1 | 7 | 13.473 | 0.10022959999999999 | - |
| cal-24 | udiff | VERIFIED | True | True | True | True | True | 1 | 5 | 12.66 | 0.09095279999999999 | - |
| cal-10 | ui-cart | VERIFIED | True | True | True | True | True | 2 | 6 | 14.465 | 0.133272 | ui/capture-summary.json, ui/cart.png |
| cal-11 | ui-cart | VERIFIED | True | True | True | True | True | 1 | 15 | 23.27 | 0.16377440000000001 | ui/capture-summary.json, ui/cart.png |
| cal-12 | ui-cart | NOT VERIFIED | True | False | True | True | True | 1 | 3 | 21.084 | 0.11866639999999999 | ui/capture-summary.json, ui/cart.png |
| cal-47 | ui-expense | VERIFIED | True | True | True | True | True | 1 | 7 | 17.674 | 0.1430624 | ui/capture-summary.json, ui/expenses.png |
| cal-48 | ui-expense | VERIFIED | True | True | True | True | True | 1 | 12 | 18.454 | 0.1537472 | ui/capture-summary.json, ui/expenses.png |
| cal-49 | ui-expense | VERIFIED | True | True | True | True | True | 1 | 6 | 15.454 | 0.14348 | ui/capture-summary.json, ui/expenses.png |
| cal-13 | ui-inventory | VERIFIED | True | True | True | True | True | 1 | 5 | 12.243 | 0.10212000000000002 | ui/capture-summary.json, ui/inventory.png |
| cal-14 | ui-inventory | VERIFIED | True | True | True | True | True | 1 | 4 | 12.652 | 0.10713280000000001 | ui/capture-summary.json, ui/inventory.png |
| cal-15 | ui-inventory | VERIFIED | True | True | True | True | True | 1 | 5 | 10.845 | 0.09903599999999999 | ui/capture-summary.json, ui/inventory.png |
| cal-37 | ui-menu | VERIFIED | True | True | True | True | True | 1 | 4 | 11.043 | 0.08676880000000001 | ui/capture-summary.json, ui/menu.png |
| cal-38 | ui-menu | VERIFIED | True | True | True | True | True | 1 | 4 | 10.253 | 0.0789544 | ui/capture-summary.json, ui/menu.png |
| cal-39 | ui-menu | VERIFIED | True | True | True | True | True | 1 | 6 | 13.272 | 0.0984736 | ui/capture-summary.json, ui/menu.png |
| cal-34 | ui-modal-dialog | VERIFIED | True | True | True | True | True | 1 | 4 | 10.649 | 0.073188 | ui/capture-summary.json, ui/modal.png |
| cal-35 | ui-modal-dialog | VERIFIED | True | True | True | True | True | 1 | 5 | 13.252 | 0.08851919999999999 | ui/capture-summary.json, ui/modal.png |
| cal-36 | ui-modal-dialog | VERIFIED | True | True | True | True | True | 1 | 5 | 9.851 | 0.08342240000000001 | ui/capture-summary.json, ui/modal.png |
| cal-43 | ui-settings | VERIFIED | True | True | True | True | True | 1 | 4 | 11.859 | 0.09793520000000001 | ui/capture-summary.json, ui/settings.png |
| cal-44 | ui-settings | VERIFIED | True | True | True | True | True | 1 | 13 | 14.853 | 0.12344399999999998 | ui/capture-summary.json, ui/settings.png |
| cal-45 | ui-settings | VERIFIED | True | True | True | True | True | 1 | 4 | 10.444 | 0.09234400000000001 | ui/capture-summary.json, ui/settings.png |
| cal-50 | ui-task-board | VERIFIED | True | True | True | True | True | 1 | 3 | 12.475 | 0.10241439999999999 | ui/board.png, ui/capture-summary.json |
| cal-51 | ui-task-board | VERIFIED | True | True | True | True | True | 1 | 3 | 6.441 | 0.0789992 | ui/board.png, ui/capture-summary.json |
| cal-52 | ui-task-board | VERIFIED | True | True | True | True | True | 2 | 6 | 16.252 | 0.12421760000000001 | ui/board.png, ui/capture-summary.json |

## Selected tasks

- `json-patch` (python_stdlib): baseline 2/3 VERIFIED (0.6667), seed commit `66d887f051bf31ca099554a1e9cdc3c626f4e92a`
- `python-bundle-lite` (python_stdlib): baseline 2/3 VERIFIED (0.6667), seed commit `552fa618ec5f4f9f13ced9d208bc93789a095288`
- `ui-cart` (ui_browser): baseline 2/3 VERIFIED (0.6667), seed commit `d3a33fcde33465cbe637ddeaae0007e53ca6dfc1`

## Rejected candidates

- `cron-expr` (python_stdlib): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `ignore-rules` (python_stdlib): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `markdown-lite` (python_stdlib): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `python-bundle` (python_stdlib): baseline 0/1 (pass rate 0.0000) - invalid calibration: 1 valid baseline run(s) of 3 required (attrition recorded)
- `rate-limit` (python_stdlib): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `slots` (python_stdlib): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `udiff` (python_stdlib): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `ui-expense` (ui_browser): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `ui-inventory` (ui_browser): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `ui-menu` (ui_browser): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `ui-modal-dialog` (ui_browser): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `ui-settings` (ui_browser): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound
- `ui-task-board` (ui_browser): baseline 3/3 (pass rate 1.0000) - ceiling: baseline pass rate 1.0000 (3/3) is above the 0.80 upper bound

## Cost, time and budget

- Runs: 46 total, 46 valid, 0 invalid
- Provider-reported cost: $9.062252 (limit $10.00, within limit: True)
- Agent wall time: 1323.925 s (22.065 min; limit 45 min, within limit: True)
- Reported tokens: input 375442, output 350901, cache read 2712320, cache write 0
- UI screenshots present and valid PNG for all UI-candidate runs: True
- All calibration rounds including superseded runs: 55 runs, $10.434423 provider-reported cost, 1503.779 s wall time; within cost limit: False; within wall limit: True
- **Budget deviation:** total spend across all archived calibration runs exceeds the $10 line by $0.434423; see calibration notes.

## Calibration notes and superseded runs

- Initial candidate suite (5): rate-limit, json-patch, slots, ui-cart, ui-inventory. Only ui-cart landed in the 20%-80% band (2/3); the other four were ceilings at 3/3.
- Because the initial suite was insufficient, supplemental candidates were added in further calibration rounds per the plan's supplement-and-recalibrate clause; the candidate suite is therefore larger than the original 4-6 target (see limits).
- Hidden suites for json-patch, ui-expense and ui-task-board were extended during calibration to cover additional task.md rules; their earlier runs are archived under trials/calibration/superseded/ and are excluded from the frozen-run pass-rate table.
- python-bundle (six-module combined task) failed its first baseline run at 231 s (NOT VERIFIED) and was not given further runs to stay inside the budget; it is recorded as rejected with invalid calibration (1 valid run of 3 required).
- Budget deviation: frozen calibration runs sum to $9.062252 (within $10.00), but all calibration runs including superseded rounds sum to $10.434423, $0.434423 over the $10 line. The superseded hidden-suite iterations were not counted by the frozen-runs budget guard; no further agent runs were started after the final frozen calibration. Agent wall time across all rounds is 1503.8 s (25.06 min), within 45 min.
- Candidate task directories under trials/tasks/ and archived runs exceed the initial 4-6 candidate target (16 candidate directories, 55 archived runs including superseded).
- Harness note: PR-6's git_capture passed `-c diff.external=` to git, which made `git diff` exit 128 and wrote git's error text into the archived calibration git-diff.patch artifacts. PR-7 drops that override in trials/harness/run_trial.py; grading and verdicts never read the patch, and all archived calibration records/verdicts/other artifacts are unaffected.
- `trials/calibration/superseded/json-patch-round1`: 3 run(s) (cal-01, cal-02, cal-03), $0.537454, 79.5 s - hidden suite extended with move-to-root coverage (move is remove+add; destination '' replaces the document); earlier 3 baseline runs predate that hidden file
- `trials/calibration/superseded/ui-expense-round1`: 3 run(s) (cal-31, cal-32, cal-33), $0.489195, 62.4 s - hidden suite extended with an exact stored-date format check; earlier 3 baseline runs predate that hidden file
- `trials/calibration/superseded/ui-task-board-round1`: 3 run(s) (cal-28, cal-29, cal-30), $0.345522, 38.0 s - hidden suite extended with new-id = max(existing ids)+1 after deleting the highest id; earlier 3 baseline runs predate that hidden file

## Artifacts and reproduction

- Run artifacts: `trials/calibration/runs/<run-id>/artifacts/` (prompt, record, transcript, diff, grader logs, verdict, UI screenshot/capture summary); sealed arm map at `trials/calibration/runs/arm-map.json`.
- Command log: `trials/calibration/run_log.jsonl`; isolation probe: `trials/calibration/isolation_probe.json`.
- Rebuild this report: `python3 trials/calibration/build_report.py --write-manifest --freeze`.
- Three-state grader self-test: `python3 trials/calibration/selftest_tasks.py`.

## Limits

- 3 baseline runs per candidate measure coarse pass rates (1/3 or 2/3 in band) with wide uncertainty
- one model configuration (deepseek-flash, effort high) and one machine
- the candidate suite grew to 16 task directories and 55 archived runs across supplemental rounds, above the initial 4-6 candidate / 12-18 run target
- all calibration runs including superseded iterations cost $10.434423, $0.43 over the $10 line; frozen calibration runs alone cost $9.062252
- method arm, sham arm and the real trial are out of scope for PR-7 (PR-8)
