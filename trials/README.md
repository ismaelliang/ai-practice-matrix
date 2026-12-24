# Trial harness

Reusable, isolated trial tooling for testing an actionable method card against
a plain task prompt. This directory currently contains only the harness
(PR-6): no trial tasks, no calibration pilot, no trial results. Task suites,
calibration runs and trial reports land in later PRs (`trials/tasks/`,
`trials/manifest.yaml`, `trials/results/`).

## Layout

```
trials/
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

A multi-task manifest (`trials/manifest.yaml`, created with the tasks in
PR-7) is validated by:

```yaml
schema_version: 1
tasks:
  - id: semver-01
    path: trials/tasks/semver-01
    notes: optional
```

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

## What is not covered here

No trial tasks, calibration, baseline pilot or real trial results are in this
PR. The harness does not validate task fairness or hidden-test coverage; the
self-test proves satisfiability and discrimination on one fixture only. Real
trials still need the pre-registered design in the plan (3 calibrated tasks,
5 runs/arm, interleaved order, sham arm, cost/time probe, owner review of
results).
