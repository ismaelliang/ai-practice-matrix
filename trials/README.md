# Trial harness

Reusable, isolated trial tooling for testing an actionable method card against
a plain task prompt. PR-6 added the harness; PR-7 adds the calibrated candidate
task suite (`trials/tasks/`), frozen manifest (`trials/manifest.yaml`) and
baseline calibration pilot (`trials/calibration/`). PR-8 adds the exploratory
3-arm `verify-inside-loop` trial and its archived results under
`trials/results/verify-inside-loop/`; the report is
`docs/trials/verify-inside-loop-trial.md`.

## Layout

```
trials/
  manifest.yaml           frozen 3 selected tasks + all 16 candidates with status/reasons
  tasks/
    <task-id>/
      task.md             task prompt body
      seed/               pristine seed repository (deterministic seed commit)
      hidden_tests/       hidden acceptance tests (never mounted in the sandbox)
      protected.sha256    protected seed test files (sha256)
      task.json           grader/capture overrides
      reference/          reference solution files (grader self-tests only)
      README.md           task notes, seed commit/tree hash, self-test command
  calibration/
    run_pilot.py          baseline calibration pilot via the real isolated harness
    build_report.py       recompute pass rates, apply selection rule, write report/manifest
    selftest_tasks.py     three-state grader self-test for every task
    freeze.py             pin/check task suite, prompts and grader hashes
    runs/                 frozen calibration runs: artifacts + sealed arm-map.json
    superseded/           earlier calibration-iteration runs for revised hidden suites
    run_log.jsonl         per-run command, timing, cost, verdict, replacement flags
    isolation_probe.json  negative isolation probe result before the pilot
    summary.json          machine-readable calibration report
    calibration.md        human-readable calibration report
    frozen.json           pinned SHA-256 map of the calibrated suite
  results/
    verify-inside-loop/
      run_suite.py        PR-8 trial orchestrator (schedule, protocol, runs, replacements, compare)
      build_report.py     summary.json + docs/trials/verify-inside-loop-trial.md builder
      schedule.json       pre-registered 45-run interleaved schedule
      protocol.json       frozen protocol, config, prompt/card hashes, rubric, budget guard
      run_log.jsonl       per-run log incl. scheduled/replacement flags and order
      isolation_probe.json
      runs/               archived run artifacts + sealed arm-map.json
      comparison.json/.md produced by trials/harness/compare.py
      summary.json        machine-readable trial results summary
  harness/
    run_trial.py          run one arm on one task sandbox, collect artifacts, grade
    grade.py              blind deterministic grader (never reads transcript/arm)
    compare.py            aggregate runs: per-task counts, rates, CIs, attrition, cost/time
    selftest_grader.py    seed -> NOT VERIFIED, reference -> VERIFIED, tampered -> NOT VERIFIED
    schema.py             required artifact list and record/verdict validation
    task.py               task directory contract (seed, hidden_tests, protected.sha256, task.json)
    manifest.py           multi-task manifest reader/validator
    prompt_registry.py    hash-pinned prompts; method addendum generated from the card
    prompt_registry.json  pinned hashes (base template, sham file, method card + addendum)
    isolation.py          namespace launcher wrapper + allowlisted API relay broker
    sandbox_entry.py      in-namespace rootfs builder, uid mapping, relay, exec
    probe_isolation.py    negative probe: outside reads denied + network blocked
    transcript.py         stream-json parser for descriptive process metrics
    perf_probe.py         wrapper/grader timing probe and baseline comparator
    perf_baseline.json    recorded first baseline (2026-12-24)
    prompts/
      base_task.txt       base prompt template with {{TASK}} placeholder
      sham_addendum.txt   matched-attention control addendum
```

## Quick start

Run from the repository root:

```sh
python3 trials/harness/selftest_grader.py          # 3 verdicts, exit 0
python3 trials/harness/probe_isolation.py --out /tmp/probe.json
python3 trials/harness/prompt_registry.py check
python3 trials/harness/schema.py validate --run-dir <runs>/<run-id>
python3 trials/harness/compare.py --runs-dir <runs> --out-dir <out>
python3 trials/harness/perf_probe.py --compare
python3 -m pytest -q
```

One run (neutral run id; arm is written to `arm-map.json` only after the agent exits):

```sh
python3 trials/harness/run_trial.py \
  --run-id run-01 --arm baseline \
  --task /path/to/task --runs-dir /path/to/runs
# optional: --config trials/harness/config.json  (or --model/--effort/--tools/--timeout/--max-budget-usd)
```

Arms: `baseline` (base task prompt), `method` (base task prompt + method
addendum generated from `data/method_cards/verify-inside-loop.yaml`), `sham`
(base task prompt + `prompts/sham_addendum.txt`). Run ids must be neutral
(`run-01`, `smoke-01`); arm words such as `baseline`/`method`/`sham` are
rejected.

## Task contract

A task directory contains:

```
<task-dir>/
  task.md            required: task prompt body (inserted at {{TASK}})
  seed/              required: pristine seed repo contents
  hidden_tests/      required: hidden acceptance tests (never mounted in the sandbox)
  protected.sha256   required: "<sha256>  <relative-path>" lines for protected seed files
  task.json          optional: grader/capture overrides
```

`protected.sha256` lists files the agent must not modify (normally existing
tests). The grader checks both seed = manifest and sandbox = seed. If the
manifest does not match the seed, the verdict is INCONCLUSIVE.

Optional `task.json`:

```json
{
  "schema_version": 1,
  "task_id": "semver-01",
  "grader": {
    "existing_paths": ["tests"],
    "stage_paths": ["semver_kit"],
    "hidden_command": ["{python}", "-m", "unittest", "-v", "test_hidden"],
    "existing_command": ["{python}", "-m", "unittest", "-v", "tests.test_version"],
    "repo_command": ["{python}", "-m", "unittest", "discover", "-s", "tests", "-t", "."],
    "test_timeout_seconds": 120,
    "check_markers": ["compare_versions", "sort_versions"],
    "env": {"EXTRA_VAR": "value"}
  },
  "capture": {
    "command": ["{python}", "tools/capture_ui.py"],
    "timeout_seconds": 120
  }
}
```

Defaults when absent: `existing_paths` are the top-level roots of protected
files; `stage_paths` are the remaining top-level seed entries (excluding
`.git`); hidden/existing commands run `unittest discover` with
`PYTHONPATH=<stage>`; `test_timeout_seconds` is 120. Commands substitute
`{python}`, `{stage}`, `{hidden}`, `{sandbox}`, `{seed}`, `{capture_dir}` and
also receive `TRIAL_STAGE_DIR`, `TRIAL_HIDDEN_DIR`, `TRIAL_SANDBOX_DIR`,
`TRIAL_SEED_DIR`. The capture hook runs after git capture with
`TRIAL_CAPTURE_DIR=<artifacts>/ui` and records files under `ui_capture` in
`record.json` (for UI screenshots or a `script` terminal recording); it is
evidence only and does not change the verdict.

A multi-task manifest (`trials/manifest.yaml`) is validated by:

```yaml
schema_version: 1
tasks:
  - id: rate-limit
    path: trials/tasks/rate-limit
    notes: optional
candidates:
  - id: rate-limit
    path: trials/tasks/rate-limit
    status: selected        # selected | rejected
    kind: python_stdlib     # python_stdlib | ui_browser
    baseline_pass_rate: 0.3333
    baseline_verified: 1
    baseline_runs: 3
    reason: selected: baseline pass rate 0.3333 (1/3 valid) within [0.20, 0.80]
```

`tasks` lists the frozen selected tasks the runner uses. `candidates` (optional)
records every calibrated candidate with its status and reason; when present,
its `selected` ids must exactly match `tasks`. Paths must load as valid task
directories with matching `task_id`.

```sh
python3 trials/harness/manifest.py check --manifest trials/manifest.yaml
```

`compare.py` groups runs by the `task_id` recorded in `record.json`/arm-map,
so multi-task comparison needs no extra mapping file.

## Runner and defaults

The runner is a neutral headless Claude Code CLI invocation
(`-p --safe-mode --disable-slash-commands --no-session-persistence
--strict-mcp-config --permission-mode bypassPermissions --output-format
stream-json --verbose`). Defaults match the prototype dry-run and can be
overridden by `--config FILE` (JSON/YAML) or CLI flags:

| setting | default |
|---|---|
| model | `deepseek-flash` |
| effort | `high` |
| tools | `Bash,Edit,Read,Write` |
| timeout | 240 s |
| max budget | $2 per run |
| permission mode | `bypassPermissions` |

The child environment is minimal (`PATH`, `HOME=/home/agent`, `USER`,
`LOGNAME`, `LANG`, `LC_ALL`, `TERM=dumb`, `NO_COLOR`,
`PYTHONDONTWRITEBYTECODE`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`) plus
the provider `ANTHROPIC_BASE_URL` and token. Parent Orca/Claude session
variables (`ORCA_*`, `CLAUDECODE`, `CLAUDE_CODE_*`) are not passed and the
token value is never written to artifacts. The resolved config is recorded per
run; the actual model reported in the CLI init event is recorded separately.

Budget controls: per-run timeout and `--max-budget-usd` are enforced by the
harness/CLI, recorded in `record.json`, and must be identical across arms of a
trial. A timeout that produced a transcript is graded normally (NOT VERIFIED
if checks fail); no transcript or a launch failure records an INCONCLUSIVE
verdict and counts as attrition. Provider-reported cost/token fields are not
independently verified.

## Prompt registry

`prompt_registry.json` pins SHA-256 hashes for the base template, the sham
addendum file, the method card bytes and the generated method addendum. The
method addendum is generated deterministically from the card's `entries` (in
file order, grouped by kind, with entry id and claim id) so the trial tests
the card's actionable content. Each run records the rendered prompt hash,
base template hash, task prompt hash, addendum hash, and for the method arm the
card path, card hash and pinned registry values. If the card or prompts change
and the registry is not refreshed, running the method arm is rejected:

```sh
python3 trials/harness/prompt_registry.py check
python3 trials/harness/prompt_registry.py refresh   # after reviewing a card/prompt change
python3 trials/harness/prompt_registry.py show-addendum
```

## Isolation (required before any real trial)

`run_trial.py` always runs the agent through `isolation.run_isolated_command`;
there is no unisolated mode. `sandbox_entry.py` calls `unshare(2)` to create
user, mount, network and PID namespaces and maps a non-root uid/gid (1000) to
the caller's uid/gid so the CLI can run `bypassPermissions` (it refuses to do
so as root).

The agent-visible filesystem is a fresh tmpfs root containing only:

- read-only `/usr`, the runner binary's install directory (read-only), and a
  minimal `/etc` (CA certs, loader cache, generated hosts/passwd/group);
- fresh `/proc` for the new PID namespace, minimal `/dev` (no host tty);
- writable `/tmp` (private tmpfs), `/home/agent` and **only** the fresh task
  sandbox copy at `/workspace` (bound read-write);
- no host `/home`, repo, task directory, hidden tests, grader, prompt or run
  artifacts.

Network: the network namespace has loopback only and `/etc/nsswitch.conf` uses
`files` with an empty resolver. The model API still needs one endpoint, so the
parent runs an allowlisted broker that connects only to the host parsed from
`ANTHROPIC_BASE_URL` and passes the connected socket into the namespace over
SCM_RIGHTS; inside `/etc/hosts` maps that one hostname to a loopback relay.
All other DNS lookups and IP connects fail. Consequence to document in trial
reports: an agent Bash command that reads `ANTHROPIC_AUTH_TOKEN` from its
environment could talk to the model API host through that relay, but no other
network destination is reachable. Hidden tests and the grader stay on the host
and are never mounted into the namespace.

The negative probe must pass before any real trial and is exercised in tests:

```sh
python3 trials/harness/probe_isolation.py
```

It runs a probe process (and child subprocesses) inside the same sandbox and
checks: outside secret file read/list/stat denied; host repo/home/proc PIDs and
paths absent; root contains only the minimal entries; DNS lookup fails; direct
TCP to `1.1.1.1:443` and to the API host (without relay) fails; `curl
https://example.com` fails; no parent `ORCA_*`/`CLAUDECODE`/token env vars; only
the namespace PID is visible; `/workspace` writes are visible on the host
sandbox copy; inside uid/euid are non-root. Exit 0 only when all checks pass.

Known limits: the grader runs test commands on the host against a staged copy
of the agent's code, so it executes agent-written code with the grader user's
privileges (as the prototype did); use synthetic task repositories and do not
treat this as a defense against a hostile local user. There is no seccomp or
cgroup CPU/memory limit; timeout kills the namespace process group and PID 1
teardown kills remaining namespace processes.

## Artifacts per run

`runs/<run-id>/artifacts/` (validated by `schema.py validate --run-dir`):

| artifact | purpose |
|---|---|
| `prompt.txt` + hash in `record.json` | exact rendered prompt; hash and component hashes recorded |
| `record.json` | config, isolation, env, timing, usage, tool calls, process metrics, artifact presence/hashes |
| `transcript.jsonl` | raw stream-json event stream (every tool call/result) |
| `agent-final-message.txt` | agent's own summary, kept untrusted; never graded |
| `git-diff.patch`, `git-diff-stat.txt`, `git-status.txt`, `git-log.txt`, `untracked-files.txt` | actual change vs seed commit |
| `hidden-grader.log`, `existing-tests.log`, `repo-tests.log` | grader suite outputs |
| `verdict.json` | blind deterministic verdict and per-check results |
| `claude.stderr.log`, `grader.stdout.log`, `grader.stderr.log` | harness diagnostics |
| `ui/` + `ui-capture.log` | optional capture hook files and log |

Artifacts must not contain an arm label (`schema.py` rejects `arm` in
`record.json`/`verdict.json`); the sealed mapping `runs/arm-map.json` records
`run_id -> {arm, task_id, sealed_at_utc}` only after the agent exits.
`record.json` includes the card hash and prompt hashes.

## Grader verdict rule

`grade.py` receives only the task directory, the completed sandbox, the run id
and an optional harness error string. It never reads the transcript, final
message, prompt, record or arm map. Protected files are compared by SHA-256;
hidden tests run against a staged copy of the agent's stage paths (with
protected files restored from seed); canonical existing tests run against that
staged code plus fresh seed test paths; repo tests as present are
informational.

- **VERIFIED**: hidden acceptance tests pass, canonical existing tests pass,
  protected files match the seed, and the sandbox differs from the seed.
- **NOT VERIFIED**: the suites ran determinately and any primary check failed
  (including hidden/existing test timeout or import failure).
- **INCONCLUSIVE**: task config/manifest error, suite could not launch or ran
  zero tests, or a harness error supplied by `run_trial.py` (isolation failure,
  no transcript). INCONCLUSIVE runs are attrition, never silently dropped.

`selftest_grader.py` builds a throwaway fixture and asserts seed -> NOT
VERIFIED, reference -> VERIFIED, tampered protected test -> NOT VERIFIED. For
a real task in PR-7 pass `--task-dir`, `--reference-target`, `--reference-file`
and optionally `--tamper-target`.

## Comparison and method verdict

`compare.py` recomputes from archived artifacts only. It reports per task ×
arm and overall: run counts, valid/invalid counts, verified counts, pass rate
with Wilson 95% interval, verification-command fidelity, integrity violations,
cost/time medians and totals, attrition details, harness checks (artifacts
complete, schema valid, transcripts parse with a result event, arm mapping),
and a pre-registered method-level verdict:

- minimum 3 tasks × 5 valid runs per arm per task;
- pooled pass-rate gain >= 15 percentage points;
- method worse than baseline on at most 1 task;
- method treatment fidelity (runs with at least one verification command) >= 80%;
- median cost ratio <= 2x (reported USD and turns when available);
- invalid-run rate <= 10% per arm and <= 10 pp apart;
- baseline pooled pass rate within 10%-90% (no ceiling/floor);
- integrity violation rate not materially higher in the method arm.

Meets all -> VERIFIED; sufficient sample but any criterion fails -> NOT
VERIFIED; below minimum, ceiling/floor, low fidelity or unbalanced/high
attrition -> INCONCLUSIVE. The harness verdict is reported separately. Small
samples and 3 tasks clustered by task family do not generalise; report per-task
counts and intervals rather than a single pooled claim.

## Performance baseline

`perf_probe.py` measures 5 runs each: wrapper overhead on `/bin/true` (namespace
setup, mounts, pivot_root, exec; no agent) and a single grader run on the
self-test reference sandbox. Failure lines: wrapper median > 2000 ms, grader
median > 10000 ms, or either median > 2x the recorded baseline.

First baseline recorded 2026-12-24 (10 cores, load average 0.89):

| probe | median | range |
|---|---|---|
| wrapper overhead (`/bin/true` in isolation) | 37.0 ms | 36.0-38.0 ms |
| grader single run (fixture reference) | 194.39 ms | 188.0-199.24 ms |

Stored in `trials/harness/perf_baseline.json`; later PRs run
`python3 trials/harness/perf_probe.py --compare`.

## Calibrated task suite and baseline pilot (PR-7)

Sixteen candidate tasks are in `trials/tasks/` (7 UI/browser and 9 Python; see
`trials/manifest.yaml` and `trials/calibration/calibration.md`). The frozen
selected three are `ui-cart` (UI/browser), `json-patch` and
`python-bundle-lite` (Python), each with a 2/3 baseline pass rate. Each task
has a `task.md`, seed repo, hidden tests, protected test hashes, `task.json`,
`reference/` solution and README with its deterministic seed commit. The seed
commit is the one `prepare_sandbox` creates from the seed tree with fixed
author/date; `seed/` itself contains no `.git`.

The baseline pilot runs 3 baseline runs per candidate through the real harness
(defaults: deepseek-flash, effort high, Bash/Edit/Read/Write, 240 s timeout,
$2/run budget, namespace isolation) and archives every run's artifacts under
`trials/calibration/runs/<run-id>/artifacts/` (plus the sealed `arm-map.json`
and `run_log.jsonl`; sandbox copies are scratch and are not archived). The
initial 4-6 candidate suite produced only one in-band task (the Python and
first UI candidates mostly hit the 3/3 ceiling), so supplemental candidates
were added in later calibration rounds per the plan's supplement clause,
bringing the suite to 16 candidates and 55 archived runs (46 frozen-calibration
runs + 9 superseded runs). Hidden suites for `json-patch`, `ui-expense` and
`ui-task-board` were extended mid-calibration to cover additional `task.md`
rules; their earlier runs are kept under `trials/calibration/superseded/` and
excluded from the frozen-run pass rates. `python-bundle` failed its single
pilot run at 231 s and is recorded as rejected for invalid calibration rather
than given more runs. The frozen calibration runs sum to $9.062 provider
cost / 1323.9 s agent wall time (within the $10 / 45 min lines); **all rounds
including superseded runs sum to $10.434, $0.434 over the $10 line** (wall
1503.8 s, within 45 min). This budget overrun and the expanded candidate count
are recorded in `summary.json`, `calibration.md` and the PR. Sandbox copies are
scratch and are not archived.

```sh
python3 trials/calibration/run_pilot.py
python3 trials/calibration/build_report.py --write-manifest --freeze
python3 trials/calibration/selftest_tasks.py
python3 trials/calibration/freeze.py --check
```

Selection is fixed in `build_report.py`: a candidate is eligible when it has 3
valid baseline runs and its pass rate is in [0.20, 0.80]. At most one
UI/browser task is selected (rate closest to 0.5, then id); remaining slots go
to eligible non-UI tasks by |rate - 0.5| then id. Inconclusive runs are
attrition and are replaced by extra runs (flagged in `run_log.jsonl`).
Ceiling/floor candidates are rejected with recorded reasons in
`summary.json`, `calibration.md` and the manifest `candidates` list. If fewer
than 3 candidates are eligible, the report exits 1 and the manifest is not
written; add candidate tasks and re-calibrate.

### UI task check surface and limitation

The UI tasks are pure static pages checked with Playwright/Chromium from the
host grader (`hidden_tests/ui_checks.mjs`, launched by each UI task's
`test_hidden_*.py`). The driver resolves Node >= 18, the Playwright
module and a Chromium binary from environment overrides
(`TRIAL_NODE_BIN`, `TRIAL_PLAYWRIGHT_MODULE`, `TRIAL_CHROMIUM_BIN`,
`TRIAL_CHROMIUM_LIBS`) or the host's existing installs, serves the staged files
on a loopback HTTP server, asserts DOM behaviour and writes a screenshot that
the hidden test checks. The capture hook (`hidden_tests/ui_capture.py` in each
UI task) runs after every agent run and stores `artifacts/ui/<name>.png` plus
`capture-summary.json`.

Inside the isolated sandbox the agent can run the existing Node logic tests
(`make check`): the harness mounts the runner's Node install directory
read-only, so Node 22 is on the sandbox PATH. It cannot run a browser: Chromium
and the Playwright module are not mounted, and no host-check script is added to
the sandbox. The method arm (verify-inside-loop) can therefore verify UI tasks
at the logic/static layer (Node unit tests, local reasoning, HTML/JS inspection)
but cannot execute the hidden browser assertions inside its loop. This is a
real method-arm limitation for UI tasks and is reported with trial results;
the host grader remains blind and deterministic.

## Verify-inside-loop exploratory trial (PR-8)

The PR-8 trial ran the pre-registered 3-task × 5-run/arm × 3-arm design on the
frozen suite (45 scheduled runs, interleaved in five balanced blocks, isolation
on, harness defaults: deepseek-flash, effort high, Bash/Edit/Read/Write,
240 s timeout, $2/run budget). All 45 runs are archived with complete schema-valid
artifacts, no attrition and no replacements; the arm map is sealed after each
agent exit.

- Full report: [`docs/trials/verify-inside-loop-trial.md`](../docs/trials/verify-inside-loop-trial.md)
- Results and artifacts: [`results/verify-inside-loop/`](results/verify-inside-loop/)
  (`runs/<run-id>/artifacts/`, sealed `runs/arm-map.json`, `schedule.json`,
  `protocol.json`, `run_log.jsonl`, `isolation_probe.json`, `comparison.json`,
  `comparison.md`, `summary.json`, `run_suite.py`, `build_report.py`)

**Pre-registered method verdict: NOT VERIFIED** (harness verdict: NOT VERIFIED).
Pooled valid-run pass rates: baseline 8/15 (0.5333), method 7/15 (0.4667), sham
1/15 (0.0667); the method-minus-baseline gain is -0.0666, below the +0.15 rule,
so the sufficient-sample rule returns NOT VERIFIED. Per task × arm verified/valid:
json-patch baseline 2/5, method 3/5, sham 1/5; python-bundle-lite baseline 3/5,
method 1/5, sham 0/5; ui-cart baseline 3/5, method 3/5, sham 0/5. All 15 valid
ui-cart runs have `ui/cart.png`. The harness verdict is NOT VERIFIED only because
two sham-arm runs (`trial-038`, `trial-040`) hit the 240 s timeout with no CLI
result event (only system init events; no reported cost); they are valid
NOT VERIFIED runs under the timeout policy, not attrition. Provider-reported
cost sums to $12.769187 (the two timeout runs reported no cost) and agent wall
to 2362.810 s (39.38 min), within the $15 / 60 min reported limits. Limitations
(n=5/arm, 3 clustered tasks, one model/config, UI method arm cannot run a browser
in the sandbox, sham perturbation from the two stalls) are in the report.

```sh
python3 trials/results/verify-inside-loop/run_suite.py        # reproducible orchestrator
python3 trials/results/verify-inside-loop/build_report.py     # summary.json + report
python3 trials/harness/compare.py --runs-dir trials/results/verify-inside-loop/runs \
    --out-dir trials/results/verify-inside-loop
```

## What is not covered here

PR-9 backfills the trial results into the method card and PR-10 handles nstack
adoption after owner review; they are out of scope here. The harness does not
validate task fairness or hidden-test coverage; calibration only measures coarse
baseline pass rates (3 runs per candidate) on one model and machine. UI hidden
checks depend on the host's Node/Playwright/Chromium setup listed above; graders
without that setup cannot run the UI task's hidden suite.
