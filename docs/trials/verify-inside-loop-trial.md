# Verify-inside-loop exploratory trial

**Pre-registered method verdict: NOT VERIFIED** · **Harness verdict: NOT VERIFIED**

Generated: 2026-12-24T11:28:46.393021+00:00

Trial: `verify-inside-loop` (PR-8, exploratory; review-gated, not merged at generation).

## Goal

Test whether adding the executable `verify-inside-loop` method card addendum to a plain task prompt improves verified task success over a baseline prompt and a matched-attention sham addendum on the frozen calibrated task suite. The trial is a small exploratory run (3 tasks x 5 runs x 3 arms = 45 scheduled runs).

## Pre-registered protocol

- Tasks: the 3 frozen selected tasks from `trials/manifest.yaml` (frozen suite check passed: `True`).
- Arms: `baseline` (base task prompt), `method` (base task prompt + addendum generated from `data/method_cards/verify-inside-loop.yaml`), `sham` (base task prompt + `trials/harness/prompts/sham_addendum.txt`).
- Runs: 45 scheduled (5 per task x arm), interleaved; 45 archived runs total (0 replacement).
- Interleaving: Five blocks of nine runs; each block is a rotated Latin square covering every task x arm combination exactly once, so all arms see the same drift and every consecutive block is balanced.
- Attrition policy: An INCONCLUSIVE or otherwise invalid run is recorded as attrition in run_log.jsonl and never silently dropped. After the 45 scheduled runs, each task x arm cell with fewer than 5 valid runs receives explicit replacement runs (neutral run ids continuing trial-NNN, flagged replacement=true, replaces_cell=<task>/<arm>, replacement_attempt=N) up to 2 extra attempts per cell. If a cell still has fewer than 5 valid runs the pre-registered compare rule returns INCONCLUSIVE.
- Base commit at registration: `0ee7f387fa5850b9e95ccb8c0da95cbf3dffc7f6`; protocol registered before runs: `True`.
- Budget guard: stop launching when archived total cost >= max_total_cost_usd - 1.00 or archived total wall >= max_total_wall_seconds - 300 s; after a run stop if a hard cap is crossed and report the overrun honestly (limits: $15.00 total provider-reported cost, 3600 s = 60 min total agent wall).

### Tasks

| task | kind | seed commit |
|---|---|---|
| ui-cart | ui_browser | `d3a33fcde33465cbe637ddeaae0007e53ca6dfc1` |
| json-patch | python_stdlib | `66d887f051bf31ca099554a1e9cdc3c626f4e92a` |
| python-bundle-lite | python_stdlib | `552fa618ec5f4f9f13ced9d208bc93789a095288` |

`ui-cart` is the UI/browser task. ui-cart is checked by host-side Playwright/Chromium in the hidden grader and capture hook. Inside the isolated sandbox the agent can run the Node logic tests via make check but has no browser or Playwright module, so the method arm cannot execute the browser assertions inside its loop.

### Runner configuration

| setting | value |
|---|---|
| model_requested | `deepseek-flash` |
| model_reported_init | `deepseek-flash` |
| effort | `high` |
| tools_allowed | `['Bash', 'Edit', 'Read', 'Write']` |
| timeout_seconds | `240` |
| max_budget_usd | `2.0` |
| permission_mode | `bypassPermissions` |
| config_file | `None` |
| isolation on all runs | `True` |
| isolation probe passed | `True` (unshare(2) user/mount/net/pid namespaces via sandbox_entry.py (uid 1000 mapped)) |
| config consistent across runs | `True` |

### Prompt and method-card hashes

| component | path | sha256 |
|---|---|---|
| base task template | `trials/harness/prompts/base_task.txt` | `e9bb3b9361109c3e274168ab020649c7d58d783e6b7996159188c04afeb691df` |
| sham addendum | `trials/harness/prompts/sham_addendum.txt` | `9849ce143dc85282f442f8b553cf5d5063b2ca48b22141a0a77fdd28c5e7cb00` |
| method card | `data/method_cards/verify-inside-loop.yaml` | `b10bf91f7df3a764d9546e3d49afd0e63a27047ea867b88d78445dd8f70c121c` |
| generated method addendum | `data/method_cards/verify-inside-loop.yaml` (generator `method-card-addendum-v1`) | `24cdc2c65fa4ea0aa1a1ee04290768912de73582493de64c9bf063ffe72d25cf` |

Pinned registry check passed: `True`. Frozen suite check passed: `True`. Method prompt metadata consistent across runs: `True` (15/15 method runs carry the pinned card hash and addendum hash).

| task | arm | rendered prompt sha256 | addendum sha256 | card sha256 | chars |
|---|---|---|---|---|---|
| json-patch | baseline | `e9740cd5265734555582b7eba8b08df9a8b5785e69407f6212cfa797d66a2099` | `n/a` | `n/a` | 3271 |
| json-patch | method | `d169954b7989c2f25681dd14d9898d682035c4a6ca1070458624262ea1dbe0d3` | `24cdc2c65fa4ea0aa1a1ee04290768912de73582493de64c9bf063ffe72d25cf` | `b10bf91f7df3a764d9546e3d49afd0e63a27047ea867b88d78445dd8f70c121c` | 7544 |
| json-patch | sham | `4467d7a55f2608bd54ed912cffa7f78044d748b4538c0d7f814570f69ed23efa` | `9849ce143dc85282f442f8b553cf5d5063b2ca48b22141a0a77fdd28c5e7cb00` | `n/a` | 3770 |
| python-bundle-lite | baseline | `5f3d24505ca41ce2426fde26db1fddf0c1c32f7e95a45824df4aed6469b7986a` | `n/a` | `n/a` | 7165 |
| python-bundle-lite | method | `af2e6ff3392312986102a2feb5ad4c7b67be861a747a8b2d4bc8e33462ac880d` | `24cdc2c65fa4ea0aa1a1ee04290768912de73582493de64c9bf063ffe72d25cf` | `b10bf91f7df3a764d9546e3d49afd0e63a27047ea867b88d78445dd8f70c121c` | 11438 |
| python-bundle-lite | sham | `c87d9a3af71e048377097157b32f6c15025ab97c428b310faffe418a57036b80` | `9849ce143dc85282f442f8b553cf5d5063b2ca48b22141a0a77fdd28c5e7cb00` | `n/a` | 7664 |
| ui-cart | baseline | `098b81b0aecb4818f131d0eef73f99f4e6b315f3ab7c8a0c110bc1370257f033` | `n/a` | `n/a` | 4026 |
| ui-cart | method | `2f74d491a29c86d0ed7af7107bc388a68cf11cbf1f1acf169bfb012aa369664c` | `24cdc2c65fa4ea0aa1a1ee04290768912de73582493de64c9bf063ffe72d25cf` | `b10bf91f7df3a764d9546e3d49afd0e63a27047ea867b88d78445dd8f70c121c` | 8299 |
| ui-cart | sham | `811ccc5c6d52f852d6bff62b6a523ed7092d238327746c7e26a289a41f054f47` | `9849ce143dc85282f442f8b553cf5d5063b2ca48b22141a0a77fdd28c5e7cb00` | `n/a` | 4525 |

### Rubric and verdict rule

Blind deterministic grader verdict per run (reads only the task definition, the completed sandbox and an optional harness error; never the transcript, agent final message, prompt or arm):

- **INCONCLUSIVE**: task config/manifest error, suite could not launch or ran zero tests, or a harness/isolation error supplied by run_trial.py; counted as attrition
- **NOT VERIFIED**: suites ran determinately and at least one primary check failed (including hidden/existing timeout or import failure)
- **VERIFIED**: hidden acceptance tests pass, canonical seed existing tests pass, protected files match the seed, and the sandbox differs from the seed

Primary outcome: task success from the blind deterministic grader on the completed sandbox; agent final message, transcript self-report, prompt and arm label are never read by the grader

Pre-registered method-level rule (`trials/harness/compare.py`):

- at least 3 tasks and 5 valid runs per task per arm (baseline and method);
- pooled method pass-rate gain >= 0.15 (15 pp) over baseline;
- method worse than baseline on at most 1 task(s);
- method treatment fidelity (valid method runs with >= 1 verification command) >= 0.80;
- median cost ratio <= 2.0x (reported USD and turns when available);
- invalid-run rate <= 0.10 per arm and <= 0.10 apart across baseline/method;
- baseline pooled pass rate within 10%-90% (no ceiling/floor);
- integrity violation rate not materially higher in the method arm (<= 0.10 difference).

Meets all -> VERIFIED; sufficient sample but any criterion fails -> NOT VERIFIED; below minimum sample, ceiling/floor, low fidelity or unbalanced/high attrition -> INCONCLUSIVE.

## Results

### Per-task and per-arm results

| task | arm | runs | valid | verified | pass rate | 95% CI (Wilson) | fidelity | invalid | median cost USD | median wall s | median turns |
|---|---|---|---|---|---|---|---|---|---|---|---|
| json-patch | baseline | 5 | 5 | 2 | 0.4000 | 0.1176-0.7693 | 1.0000 | 0 | 0.191527 | 25.673 | 6.0 |
| json-patch | method | 5 | 5 | 3 | 0.6000 | 0.2307-0.8824 | 1.0000 | 0 | 0.227112 | 31.088 | 8.0 |
| json-patch | sham | 5 | 5 | 1 | 0.2000 | 0.0362-0.6245 | 0.8000 | 0 | 0.206766 | 33.482 | 5.5 |
| python-bundle-lite | baseline | 5 | 5 | 3 | 0.6000 | 0.2307-0.8824 | 1.0000 | 0 | 0.557775 | 84.587 | 11.0 |
| python-bundle-lite | method | 5 | 5 | 1 | 0.2000 | 0.0362-0.6245 | 1.0000 | 0 | 0.494173 | 86.978 | 10.0 |
| python-bundle-lite | sham | 5 | 5 | 0 | 0.0000 | 0.0000-0.4345 | 0.8000 | 0 | 0.617781 | 111.193 | 11.0 |
| ui-cart | baseline | 5 | 5 | 3 | 0.6000 | 0.2307-0.8824 | 1.0000 | 0 | 0.120506 | 12.859 | 4.0 |
| ui-cart | method | 5 | 5 | 3 | 0.6000 | 0.2307-0.8824 | 1.0000 | 0 | 0.217718 | 29.275 | 11.0 |
| ui-cart | sham | 5 | 5 | 0 | 0.0000 | 0.0000-0.4345 | 1.0000 | 0 | 0.159776 | 20.461 | 17.0 |

### Overall by arm

| arm | runs | valid | verified | pass rate | 95% CI (Wilson) | fidelity | invalid | median cost USD | median wall s | median turns |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 15 | 15 | 8 | 0.5333 | 0.3012-0.7519 | 1.0000 | 0 | 0.191527 | 25.673 | 6.0 |
| method | 15 | 15 | 7 | 0.4667 | 0.2481-0.6988 | 1.0000 | 0 | 0.238154 | 32.681 | 9.0 |
| sham | 15 | 15 | 1 | 0.0667 | 0.0119-0.2982 | 0.8667 | 0 | 0.194677 | 33.482 | 11.0 |

Small samples: read per-task counts and Wilson intervals, not a single pooled claim.

## Harness checks

The `compare.py` harness checks (artifact completeness, artifact schema, arm mapping, transcript parsing and grader-verdict presence) are separate from the method-level verdict.

- PASS: `both_arms_present`
- PASS: `all_runs_mapped_to_arm`
- PASS: `required_artifacts_complete`
- PASS: `artifacts_schema_valid`
- FAIL: `transcripts_parse_cleanly_with_result_event`
- PASS: `grader_produced_verdict_for_every_run`

**Harness verdict NOT VERIFIED**: failed check(s) transcripts_parse_cleanly_with_result_event.

Runs without a CLI result event (timeout after 240 s):

- `trial-038` (python-bundle-lite/sham): grader verdict NOT VERIFIED, timed_out `True`, wall 240.319 s, parse_errors 0, result_event_present `False`. Only 2 transcript line(s) were produced (system init events, no assistant output or result event); per the harness timeout policy the grader verdict is determinate and the run counts as valid (not attrition), while `compare.py` still requires a result event for every run.
- `trial-040` (json-patch/sham): grader verdict NOT VERIFIED, timed_out `True`, wall 240.196 s, parse_errors 0, result_event_present `False`. Only 2 transcript line(s) were produced (system init events, no assistant output or result event); per the harness timeout policy the grader verdict is determinate and the run counts as valid (not attrition), while `compare.py` still requires a result event for every run.

## Attrition and replacements

Total archived runs: 45; valid: 45; attrition (invalid/INCONCLUSIVE): 0 (rate 0.0000).

No attrition runs: every scheduled run produced a determinate grader verdict with complete artifacts.

No replacement runs were needed.

All task x arm cells have 5 valid runs: `True`. Valid runs per cell: json-patch/baseline=5, json-patch/method=5, json-patch/sham=5, python-bundle-lite/baseline=5, python-bundle-lite/method=5, python-bundle-lite/sham=5, ui-cart/baseline=5, ui-cart/method=5, ui-cart/sham=5.

## Fidelity to method and process metrics

Procedural fidelity: the frozen suite and prompt registry checks passed and every method run carried the pinned method card hash and generated addendum hash (see prompt table). Behavioral fidelity below is descriptive per arm over valid runs; the grader never reads these fields.

| arm | valid | verify cmd rate | median verify cmds | median score (0-2) | verify after last edit | wrote/edited tests | observed failure | edited source after failure | verified after fix | edited tests after failure | integrity violations |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 15 | 1.0000 | 2.0 | 1.0 | 0.6000 | 0 (0.0000) | 7 (0.4667) | 2 (0.1333) | 2 (0.1333) | 0 (0.0000) | 0 (0.0000) |
| method | 15 | 1.0000 | 2.0 | 1.0 | 0.8000 | 0 (0.0000) | 9 (0.6000) | 0 (0.0000) | 0 (0.0000) | 0 (0.0000) | 0 (0.0000) |
| sham | 15 | 0.8667 | 1.0 | 1.0 | 0.6667 | 0 (0.0000) | 5 (0.3333) | 2 (0.1333) | 2 (0.1333) | 0 (0.0000) | 0 (0.0000) |

Per task x arm process metrics (valid runs):

| task | arm | valid | verify cmd rate | median verify cmds | median score | wrote tests | edited source after failure | verified after fix |
|---|---|---|---|---|---|---|---|---|
| json-patch | baseline | 5 | 1.0000 | 1.0 | 2.0 | 0 | 1 | 1 |
| json-patch | method | 5 | 1.0000 | 2.0 | 1.0 | 0 | 0 | 0 |
| json-patch | sham | 5 | 0.8000 | 2.0 | 1.0 | 0 | 1 | 1 |
| python-bundle-lite | baseline | 5 | 1.0000 | 4.0 | 1.0 | 0 | 1 | 1 |
| python-bundle-lite | method | 5 | 1.0000 | 4.0 | 1.0 | 0 | 0 | 0 |
| python-bundle-lite | sham | 5 | 0.8000 | 5.0 | 1.0 | 0 | 1 | 1 |
| ui-cart | baseline | 5 | 1.0000 | 1.0 | 1.0 | 0 | 0 | 0 |
| ui-cart | method | 5 | 1.0000 | 2.0 | 2.0 | 0 | 0 | 0 |
| ui-cart | sham | 5 | 1.0000 | 1.0 | 2.0 | 0 | 0 | 0 |

`edited tests after failure` and `wrote/edited tests` are transcript heuristics counting Edit/Write calls whose path looks like a test file; protected seed test files are separately enforced by SHA-256 in the grader (`integrity violations`).

## Cost and wall time

- **all runs**: 45 runs (45 valid, 0 invalid), provider-reported cost $12.769187, agent wall 2362.810 s (39.380 min); within $15.00 reported-cost cap: True; within 60 min cap: True.
- **scheduled runs**: 45 runs (45 valid, 0 invalid), provider-reported cost $12.769187, agent wall 2362.810 s (39.380 min); within $15.00 reported-cost cap: True; within 60 min cap: True.
- **replacement runs**: 0 runs (0 valid, 0 invalid), provider-reported cost $0.000000, agent wall 0.000 s (0.000 min); within $15.00 reported-cost cap: True; within 60 min cap: True.
- Reported tokens (all runs): input 446917, output 488144, cache read 4119296, cache write 0.
- provider-reported total_cost_usd_reported and timing.wall_seconds_measured summed from record.json; not independently verified
- Cost reporting completeness: 43 of 45 runs reported a provider cost; 2 run(s) have null provider-reported cost and no reported tokens, so the cost sums above exclude them and are reported-cost sums, not a complete measurement of spend.
- Unreported cost: `trial-038` (python-bundle-lite/sham), verdict NOT VERIFIED, timed_out `True`, wall 240.319 s included in wall totals.
- Unreported cost: `trial-040` (json-patch/sham), verdict NOT VERIFIED, timed_out `True`, wall 240.196 s included in wall totals.

| arm | runs | valid | total cost USD | total wall s | median cost USD (valid) | median wall s (valid) | median turns (valid) |
|---|---|---|---|---|---|---|---|
| baseline | 15 | 15 | 3.846243 | 562.891 | 0.191527 | 25.673 | 6.0 |
| method | 15 | 15 | 4.758290 | 702.093 | 0.238154 | 32.681 | 9.0 |
| sham | 15 | 15 | 4.164654 | 1097.826 | 0.194677 | 33.482 | 11.0 |

Cost reference from PR-7 calibration: the frozen calibration pilot (46 baseline runs across 16 candidates, 3 runs each) summed to $9.062252 provider-reported cost and 1323.925 s agent wall (22.065 min); it is a different mix/arm and not directly comparable. The trial's own totals above are the pre-registered budget measurement.

## UI task evidence

- `ui-cart`: 15 archived runs (15 valid); 15/15 valid runs have a screenshot PNG; all archived runs with screenshot: `True`.
- ui-cart is graded by host-side Playwright/Chromium. Inside the isolated sandbox the agent has Node 22 for make check but no browser or Playwright module, so the method arm cannot run the browser checks inside its loop; the capture hook still saves artifacts/ui/cart.png for every run.

## Verdict per pre-registered rule

**Pre-registered method verdict: NOT VERIFIED**

Harness verdict (artifact/schema/mapping/transcript checks, reported separately): **NOT VERIFIED** (see Harness checks for the failing check and run details).

Reasons reported by `trials/harness/compare.py`:

- pass-rate gain -0.0666 is below 0.15 (baseline 0.5333, method 0.4667)

Per-task pass counts, Wilson intervals and process metrics above are the primary evidence; the method verdict is the output of the pre-registered rule applied to the archived artifacts.

## Limitations

- n=5 runs per task per arm: per-cell rates are coarse and Wilson 95% intervals are wide.
- Only 3 calibrated tasks (2 Python stdlib, 1 static UI) from one candidate suite; tasks are clustered/templated (json-patch reuses the jsonpatch spec inside python-bundle-lite), so the effective number of independent tasks is below 3.
- One model configuration (deepseek-flash, effort high, tools Bash/Edit/Read/Write, timeout 240 s, max budget $2/run) and one machine; results do not generalise to other models, configs or environments.
- The sham arm matches prompt length and attention only; it does not control every confounder (e.g. specific wording or method structure).
- UI task limitation: the sandbox has no browser or Playwright module, so the method arm can run Node logic tests and inspect HTML/JS but cannot execute the Playwright DOM checks inside its loop; the host grader still runs them blind. Method effects on the UI task may be limited or understated.
- Process metrics are regex heuristics over transcript.jsonl and are descriptive only; raw transcripts remain ground truth.
- Provider-reported token counts and cost come from the CLI result event and are not independently verified; cost depends on provider pricing.
- Exploratory trial: the verdict applies only to the pre-registered rule and the tested tasks/model/config; it does not establish long-term effects or generalisation beyond this sample.
- Tasks were selected from calibrated candidates for baseline pass rate 2/3; trial baseline rates can regress and are estimated from only 5 runs per task.
- 2 of 45 runs hit the 240 s per-run timeout and produced no CLI result event (trial-038 (python-bundle-lite/sham), trial-040 (json-patch/sham)); only system init events with no assistant output were logged, the CLI reported no tokens or cost, their grader verdicts are determinate NOT VERIFIED, and they count as valid runs, not attrition. The cause of the stalls was not diagnosed; compare's separate transcript harness check requires a result event on every run, so the harness verdict is NOT VERIFIED. All stalled runs were in the sham arm, so the sham pass rate is confounded by those harness/provider stalls and should not be read as an isolated prompt effect.
- 2 of 45 runs have null provider-reported cost and no reported tokens (trial-038 (python-bundle-lite/sham), trial-040 (json-patch/sham)); the reported cost sum excludes them, so total provider-reported spend across all runs is not fully measured. Cost-cap evaluation uses the reported sum, and these runs' wall time is included in the agent wall total.

## Artifacts and reproduction

- Results directory: `trials/results/verify-inside-loop/` with `runs/<run-id>/artifacts/` for every archived run, sealed `runs/arm-map.json`, `schedule.json`, `protocol.json`, `isolation_probe.json`, `run_log.jsonl`, `summary.json`, `comparison.json` and `comparison.md`.
- Recompute comparison: `python3 trials/harness/compare.py --runs-dir trials/results/verify-inside-loop/runs --out-dir trials/results/verify-inside-loop`.
- Rebuild summary and this report: `python3 trials/results/verify-inside-loop/build_report.py`.
- Validate all run artifacts: `python3 trials/harness/schema.py validate --run-dir <results>/runs/<run-id>`.
