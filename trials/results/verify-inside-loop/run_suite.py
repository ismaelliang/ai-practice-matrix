#!/usr/bin/env python3
"""Run the pre-registered exploratory verify-inside-loop trial.

Reads the frozen selected tasks from trials/manifest.yaml (json-patch,
python-bundle-lite, ui-cart), writes schedule.json and protocol.json before
launching any agent run, then runs 3 tasks x 3 arms x 5 interleaved runs (45
scheduled runs) through trials/harness/run_trial.py with the frozen harness
config and namespace isolation on. INCONCLUSIVE/invalid runs are recorded as
attrition and, after the scheduled 45, replaced up to 2 extra attempts per
task x arm cell so each cell reaches 5 valid runs when possible. Every
replacement is flagged in run_log.jsonl. The runner stops launching new runs
when the archived provider-reported cost or agent wall time approaches the
plan caps ($15 / 60 min) and never silently raises them.

Archived layout (defaults under trials/results/verify-inside-loop/):
    schedule.json        pre-registered interleaved schedule (45 entries)
    protocol.json        frozen protocol/config/rubric/prompt hashes
    isolation_probe.json negative isolation probe before the runs
    run_log.jsonl        one line per attempted run (scheduled and replacement)
    runs/<run-id>/artifacts/  run artifacts copied from the harness scratch run
    runs/arm-map.json    sealed run_id -> arm/task mapping
    comparison.json/.md  written by trials/harness/compare.py after the runs

Usage:
    python3 trials/results/verify-inside-loop/run_suite.py
"""

import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
HARNESS_DIR = os.path.join(REPO_ROOT, "trials", "harness")
CALIBRATION_DIR = os.path.join(REPO_ROOT, "trials", "calibration")
for _path in (HARNESS_DIR, CALIBRATION_DIR):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compare  # noqa: E402
import freeze  # noqa: E402
import manifest as manifest_module  # noqa: E402
import prompt_registry  # noqa: E402
import run_trial as run_trial_module  # noqa: E402

ARMS = ("baseline", "method", "sham")
RUNS_PER_TASK_PER_ARM = 5
MAX_REPLACEMENT_ATTEMPTS = 2
DEFAULT_MAX_TOTAL_COST_USD = 15.0
DEFAULT_MAX_TOTAL_WALL_SECONDS = 60 * 60
# Pre-launch guard: stop while approaching the hard caps so a bounded overshoot
# is unlikely; any run that still crosses a hard cap is reported honestly.
COST_APPROACH_MARGIN_USD = 1.0
WALL_APPROACH_MARGIN_SECONDS = 300.0

DEFAULT_RUNS_DIR = os.path.join(HERE, "runs")
DEFAULT_LOG = os.path.join(HERE, "run_log.jsonl")
DEFAULT_SCHEDULE = os.path.join(HERE, "schedule.json")
DEFAULT_PROTOCOL = os.path.join(HERE, "protocol.json")
DEFAULT_PROBE = os.path.join(HERE, "isolation_probe.json")
DEFAULT_MANIFEST = os.path.join(REPO_ROOT, "trials", "manifest.yaml")
DEFAULT_FROZEN = os.path.join(REPO_ROOT, "trials", "calibration", "frozen.json")

PRE_REGISTERED_CONFIG = {
    "runner": run_trial_module.DEFAULT_CONFIG["runner"],
    "model": run_trial_module.DEFAULT_CONFIG["model"],
    "effort": run_trial_module.DEFAULT_CONFIG["effort"],
    "tools": list(run_trial_module.DEFAULT_CONFIG["tools"]),
    "timeout_seconds": run_trial_module.DEFAULT_CONFIG["timeout_seconds"],
    "max_budget_usd": run_trial_module.DEFAULT_CONFIG["max_budget_usd"],
    "permission_mode": run_trial_module.DEFAULT_CONFIG["permission_mode"],
}


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def write_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False, sort_keys=True)
        handle.write("\n")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_head(repo_root):
    try:
        completed = subprocess.run(
            ["git", "-C", repo_root, "rev-parse", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=15,
        )
    except Exception:
        return None
    return completed.stdout.strip() if completed.returncode == 0 else None


def build_schedule(task_ids, arms=ARMS, blocks=RUNS_PER_TASK_PER_ARM):
    """Deterministic interleaved schedule.

    Each block of 9 runs covers every task x arm combination exactly once via a
    rotated Latin square, so every consecutive block is balanced across tasks
    and arms and drift cannot favour one arm. Five blocks give 45 runs
    (5 per task x arm).
    """
    task_ids = list(task_ids)
    arms = list(arms)
    if len(task_ids) != 3 or len(arms) != 3:
        raise ValueError("the pre-registered schedule expects 3 tasks and 3 arms")
    entries = []
    position = 0
    for block in range(blocks):
        for index in range(len(task_ids) * len(arms)):
            position += 1
            task_id = task_ids[(index % len(task_ids) + block) % len(task_ids)]
            arm = arms[
                ((index // len(task_ids)) + index + block) % len(arms)
            ]
            entries.append(
                {
                    "position": position,
                    "run_id": "trial-%03d" % position,
                    "block": block + 1,
                    "task_id": task_id,
                    "arm": arm,
                }
            )
    return entries


def schedule_balance_ok(schedule, task_ids, arms=ARMS, blocks=RUNS_PER_TASK_PER_ARM):
    if len(schedule) != len(task_ids) * len(arms) * blocks:
        return False
    for block in range(1, blocks + 1):
        combos = [
            (entry["task_id"], entry["arm"])
            for entry in schedule
            if entry.get("block") == block
        ]
        expected = {(task, arm) for task in task_ids for arm in arms}
        if len(combos) != len(expected) or set(combos) != expected:
            return False
    counts = {}
    for entry in schedule:
        key = (entry["task_id"], entry["arm"])
        counts[key] = counts.get(key, 0) + 1
    return all(
        counts.get((task, arm)) == blocks for task in task_ids for arm in arms
    )


def run_probe(probe_path):
    command = [
        sys.executable,
        os.path.join(HARNESS_DIR, "probe_isolation.py"),
        "--out",
        probe_path,
    ]
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=120,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            "isolation probe failed (exit %s): %s %s"
            % (completed.returncode, completed.stdout[-1500:], completed.stderr[-1500:])
        )
    result = load_json(probe_path)
    if not isinstance(result, dict) or result.get("passed") is not True:
        raise RuntimeError("isolation probe did not report passed=true")
    return result


def build_protocol(
    repo_root,
    manifest_path,
    tasks,
    schedule_path,
    schedule,
    config,
    max_total_cost_usd,
    max_total_wall_seconds,
    probe,
    probe_path,
):
    frozen_path = os.path.join(repo_root, "trials", "calibration", "frozen.json")
    registry_path = os.path.join(repo_root, "trials", "harness", "prompt_registry.json")
    frozen_errors = freeze.check_frozen(frozen_path, repo_root)
    registry_errors = prompt_registry.check_registry(repo_root)
    registry = load_json(registry_path) or {}
    frozen = load_json(frozen_path) or {}
    method_arm = (registry.get("arms") or {}).get("method") or {}
    sham_arm = (registry.get("arms") or {}).get("sham") or {}
    task_entries = []
    for entry in tasks:
        task = entry["task"]
        task_entries.append(
            {
                "id": entry["id"],
                "path": os.path.relpath(entry["path"], repo_root).replace(os.sep, "/"),
                "kind": "ui_browser" if task.capture_command else "python_stdlib",
                "seed_commit": None,
            }
        )
    for task_entry in task_entries:
        readme = os.path.join(repo_root, task_entry["path"], "README.md")
        if os.path.isfile(readme):
            text = open(readme, "r", encoding="utf-8").read()
            for line in text.splitlines():
                if "seed commit" in line:
                    task_entry["readme_seed_line"] = line.strip()
                    break
    return {
        "schema_version": 1,
        "trial_id": "verify-inside-loop",
        "generated_at_utc": utc_now(),
        "registered_before_runs": True,
        "base_commit": git_head(repo_root),
        "manifest": os.path.relpath(manifest_path, repo_root).replace(os.sep, "/"),
        "tasks": task_entries,
        "arms": {
            "baseline": "base task prompt only (trials/harness/prompts/base_task.txt)",
            "method": (
                "base task prompt + method addendum generated deterministically from "
                "data/method_cards/verify-inside-loop.yaml (prompt_registry.py)"
            ),
            "sham": (
                "base task prompt + matched-attention sham addendum "
                "(trials/harness/prompts/sham_addendum.txt)"
            ),
        },
        "runs_per_task_per_arm": RUNS_PER_TASK_PER_ARM,
        "scheduled_runs": len(schedule),
        "schedule_path": os.path.relpath(schedule_path, repo_root).replace(os.sep, "/"),
        "schedule_sha256": sha256_file(schedule_path),
        "interleaving": (
            "Five blocks of nine runs; each block is a rotated Latin square covering "
            "every task x arm combination exactly once, so all arms see the same "
            "drift and every consecutive block is balanced."
        ),
        "attrition_policy": (
            "An INCONCLUSIVE or otherwise invalid run is recorded as attrition in "
            "run_log.jsonl and never silently dropped. After the 45 scheduled runs, "
            "each task x arm cell with fewer than 5 valid runs receives explicit "
            "replacement runs (neutral run ids continuing trial-NNN, flagged "
            "replacement=true, replaces_cell=<task>/<arm>, replacement_attempt=N) up "
            "to %d extra attempts per cell. If a cell still has fewer than 5 valid "
            "runs the pre-registered compare rule returns INCONCLUSIVE." % MAX_REPLACEMENT_ATTEMPTS
        ),
        "max_replacement_attempts_per_cell": MAX_REPLACEMENT_ATTEMPTS,
        "budget": {
            "max_total_cost_usd": max_total_cost_usd,
            "max_total_wall_seconds": max_total_wall_seconds,
            "measured_from": (
                "summed record.json usage.total_cost_usd_reported and "
                "timing.wall_seconds_measured across all archived runs"
            ),
            "pre_launch_guard": (
                "stop launching when archived total cost >= max_total_cost_usd - %.2f "
                "or archived total wall >= max_total_wall_seconds - %.0f s; after a "
                "run stop if a hard cap is crossed and report the overrun honestly"
                % (COST_APPROACH_MARGIN_USD, WALL_APPROACH_MARGIN_SECONDS)
            ),
        },
        "config": config,
        "isolation": {
            "required_on_every_run": True,
            "mechanism": probe.get("mechanism"),
            "probe_passed": probe.get("passed"),
            "probe_failed_checks": probe.get("failed_checks"),
            "probe_path": os.path.relpath(probe_path, repo_root).replace(os.sep, "/"),
        },
        "prompt_registry": {
            "registry_path": "trials/harness/prompt_registry.json",
            "registry_check_passed": not registry_errors,
            "registry_errors": registry_errors,
            "base_template": registry.get("base_template"),
            "baseline": (registry.get("arms") or {}).get("baseline"),
            "sham": sham_arm,
            "method": method_arm,
        },
        "frozen_suite": {
            "frozen_path": "trials/calibration/frozen.json",
            "check_passed": not frozen_errors,
            "check_errors": frozen_errors,
            "frozen_file_sha256": sha256_file(frozen_path) if os.path.isfile(frozen_path) else None,
            "pinned_card_sha256": (frozen.get("files") or {}).get(
                "data/method_cards/verify-inside-loop.yaml"
            ),
        },
        "rubric": {
            "grader_verdicts": {
                "VERIFIED": (
                    "hidden acceptance tests pass, canonical seed existing tests pass, "
                    "protected files match the seed, and the sandbox differs from the seed"
                ),
                "NOT VERIFIED": (
                    "suites ran determinately and at least one primary check failed "
                    "(including hidden/existing timeout or import failure)"
                ),
                "INCONCLUSIVE": (
                    "task config/manifest error, suite could not launch or ran zero "
                    "tests, or a harness/isolation error supplied by run_trial.py; "
                    "counted as attrition"
                ),
            },
            "primary_outcome": (
                "task success from the blind deterministic grader on the completed "
                "sandbox; agent final message, transcript self-report, prompt and arm "
                "label are never read by the grader"
            ),
            "method_rule": compare.METHOD_RULE,
        },
        "ui_task_note": (
            "ui-cart is checked by host-side Playwright/Chromium in the hidden grader "
            "and capture hook. Inside the isolated sandbox the agent can run the Node "
            "logic tests via make check but has no browser or Playwright module, so "
            "the method arm cannot execute the browser assertions inside its loop."
        ),
    }


def append_log(path, entry):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


def read_log(path):
    entries = []
    if not os.path.isfile(path):
        return entries
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if isinstance(item, dict) and item.get("run_id"):
                entries.append(item)
    return entries


def merge_arm_map_entry(runs_dir, run_id, entry):
    path = os.path.join(runs_dir, "arm-map.json")
    existing = load_json(path)
    runs = {}
    if isinstance(existing, dict) and isinstance(existing.get("runs"), dict):
        runs = dict(existing["runs"])
    elif isinstance(existing, dict):
        runs = {
            key: value
            for key, value in existing.items()
            if isinstance(value, dict) and "arm" in value
        }
    runs[run_id] = entry
    write_json(
        path,
        {"schema_version": 1, "sealed_after_agent_exit": True, "runs": runs},
    )


def next_run_number(runs_dir, logged_ids):
    highest = 0
    candidates = set(logged_ids)
    if os.path.isdir(runs_dir):
        candidates.update(os.listdir(runs_dir))
    for name in candidates:
        if name.startswith("trial-"):
            suffix = name[len("trial-"):]
            if suffix.isdigit():
                highest = max(highest, int(suffix))
    return highest + 1


def archived_totals(runs_dir):
    cost = 0.0
    wall = 0.0
    runs = 0
    if not os.path.isdir(runs_dir):
        return 0.0, 0.0, 0
    for entry in sorted(os.listdir(runs_dir)):
        record_path = os.path.join(runs_dir, entry, "artifacts", "record.json")
        if not os.path.isfile(record_path):
            continue
        record = load_json(record_path) or {}
        runs += 1
        value = (record.get("usage") or {}).get("total_cost_usd_reported")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            cost += float(value)
        value = (record.get("timing") or {}).get("wall_seconds_measured")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            wall += float(value)
    return round(cost, 6), round(wall, 3), runs


def budget_stop_reason(
    total_cost, total_wall, max_total_cost_usd, max_total_wall_seconds
):
    cost_threshold = max_total_cost_usd - COST_APPROACH_MARGIN_USD
    wall_threshold = max_total_wall_seconds - WALL_APPROACH_MARGIN_SECONDS
    if total_cost >= max_total_cost_usd:
        return "cost hard cap reached: $%.6f >= $%.2f" % (total_cost, max_total_cost_usd)
    if total_wall >= max_total_wall_seconds:
        return "wall hard cap reached: %.1f >= %.1f s" % (total_wall, max_total_wall_seconds)
    if total_cost >= cost_threshold:
        return (
            "approaching cost cap: $%.6f >= $%.2f (cap $%.2f)"
            % (total_cost, cost_threshold, max_total_cost_usd)
        )
    if total_wall >= wall_threshold:
        return (
            "approaching wall cap: %.1f >= %.1f s (cap %.1f s)"
            % (total_wall, wall_threshold, max_total_wall_seconds)
        )
    return None


def cell_valid_counts(runs_dir):
    arm_map = compare.load_arm_map(os.path.join(runs_dir, "arm-map.json"))
    counts = {}
    if not os.path.isdir(runs_dir):
        return counts
    for name in sorted(os.listdir(runs_dir)):
        run_dir = os.path.join(runs_dir, name)
        if not os.path.isdir(run_dir) or not os.path.isdir(os.path.join(run_dir, "artifacts")):
            continue
        summary = compare.summarize_run(name, run_dir, arm_map.get(name) or {})
        if summary["valid"]:
            key = (summary["task_id"], summary["arm"])
            counts[key] = counts.get(key, 0) + 1
    return counts


def execute_run(entry, task_dir, runs_dir, scratch_root, task_entry=None, claude_bin=None):
    run_id = entry["run_id"]
    run_trial_path = os.path.join(HARNESS_DIR, "run_trial.py")
    command = [
        sys.executable,
        run_trial_path,
        "--run-id",
        run_id,
        "--arm",
        entry["arm"],
        "--task",
        task_dir,
        "--runs-dir",
        scratch_root,
    ]
    if claude_bin:
        command.extend(["--claude-bin", claude_bin])
    started_at = utc_now()
    timed_out = False
    try:
        completed = subprocess.run(
            command,
            cwd=REPO_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=1200,
        )
        returncode = completed.returncode
        stdout = completed.stdout or ""
        stderr = completed.stderr or ""
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        returncode = None
        stdout = exc.stdout or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        stderr = "run_trial subprocess timed out after 1200 s"
    ended_at = utc_now()
    scratch_run = os.path.join(scratch_root, run_id)
    target_artifacts = os.path.join(runs_dir, run_id, "artifacts")
    if os.path.isdir(os.path.join(scratch_run, "artifacts")):
        if os.path.isdir(os.path.join(runs_dir, run_id)):
            shutil.rmtree(os.path.join(runs_dir, run_id))
        shutil.copytree(os.path.join(scratch_run, "artifacts"), target_artifacts)
    scratch_map = load_json(os.path.join(scratch_root, "arm-map.json")) or {}
    scratch_runs = scratch_map.get("runs", {}) if isinstance(scratch_map, dict) else {}
    arm_entry = scratch_runs.get(run_id) if isinstance(scratch_runs, dict) else None
    if isinstance(arm_entry, dict):
        merge_arm_map_entry(runs_dir, run_id, arm_entry)
    shutil.rmtree(scratch_run, ignore_errors=True)

    fallback_entry = {
        "arm": entry["arm"],
        "task_id": entry["task_id"],
        "sealed_at_utc": None,
    }
    run_dir = os.path.join(runs_dir, run_id)
    summary = compare.summarize_run(
        run_id, run_dir, arm_entry if isinstance(arm_entry, dict) else fallback_entry
    )
    record = load_json(os.path.join(target_artifacts, "record.json")) or {}
    verdict_doc = load_json(os.path.join(target_artifacts, "verdict.json")) or {}
    run_trial_error = None
    if timed_out:
        run_trial_error = "run_trial subprocess timed out after 1200 s"
    elif returncode != 0:
        run_trial_error = "run_trial exited %s: %s" % (returncode, stderr[-1000:])
    elif isinstance(record, dict):
        run_trial_error = (record.get("isolation") or {}).get("entry_error")
    valid = bool(summary["valid"]) and not run_trial_error
    timing = record.get("timing") or {}
    usage = record.get("usage") or {}
    process = record.get("process_metrics") or {}
    ui_capture = record.get("ui_capture") or {}
    log_entry = {
        "run_id": run_id,
        "task_id": entry["task_id"],
        "arm": entry["arm"],
        "phase": "replacement" if entry.get("replacement") else "scheduled",
        "schedule_position": entry.get("position"),
        "block": entry.get("block"),
        "replacement": bool(entry.get("replacement", False)),
        "replaces_cell": entry.get("replaces_cell"),
        "replacement_attempt": entry.get("replacement_attempt"),
        "valid": valid,
        "verdict": verdict_doc.get("verdict"),
        "invalid_reasons": list(summary["invalid_reasons"]),
        "run_trial_error": run_trial_error,
        "timed_out": timed_out,
        "run_trial_returncode": returncode,
        "cost_usd": usage.get("total_cost_usd_reported"),
        "wall_seconds": timing.get("wall_seconds_measured"),
        "num_turns": timing.get("num_turns"),
        "verification_command_count": process.get("verification_command_count"),
        "ui_capture_files": ui_capture.get("files", []),
        "started_at_utc": started_at,
        "ended_at_utc": ended_at,
        "command": command,
        "run_trial_stdout_tail": stdout[-500:],
        "run_trial_stderr_tail": stderr[-500:],
    }
    return log_entry


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=REPO_ROOT)
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST)
    parser.add_argument("--runs-dir", default=DEFAULT_RUNS_DIR)
    parser.add_argument("--log", default=DEFAULT_LOG)
    parser.add_argument("--schedule", default=DEFAULT_SCHEDULE)
    parser.add_argument("--protocol", default=DEFAULT_PROTOCOL)
    parser.add_argument("--probe-out", default=DEFAULT_PROBE)
    parser.add_argument("--max-total-cost", type=float, default=DEFAULT_MAX_TOTAL_COST_USD)
    parser.add_argument(
        "--max-total-wall-seconds", type=float, default=DEFAULT_MAX_TOTAL_WALL_SECONDS
    )
    parser.add_argument("--claude-bin", default=None, help="override runner binary (testing only)")
    parser.add_argument(
        "--limit-scheduled",
        type=int,
        default=0,
        help="testing only: run only the first N scheduled entries (0 = all)",
    )
    args = parser.parse_args(argv)
    repo_root = os.path.abspath(args.repo_root)
    runs_dir = os.path.abspath(args.runs_dir)
    log_path = os.path.abspath(args.log)
    schedule_path = os.path.abspath(args.schedule)
    protocol_path = os.path.abspath(args.protocol)
    probe_path = os.path.abspath(args.probe_out)
    manifest_path = os.path.abspath(args.manifest)

    try:
        entries = manifest_module.load_manifest(manifest_path, repo_root)
    except manifest_module.ManifestError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    task_ids = [entry["id"] for entry in entries]
    tasks_by_id = {entry["id"]: entry for entry in entries}
    schedule = build_schedule(task_ids)
    if not schedule_balance_ok(schedule, task_ids):
        print("error: schedule is not balanced", file=sys.stderr)
        return 2
    if args.limit_scheduled:
        schedule = schedule[: args.limit_scheduled]

    frozen_errors = freeze.check_frozen(os.path.join(repo_root, "trials/calibration/frozen.json"), repo_root)
    if frozen_errors:
        for error in frozen_errors:
            print("FAIL: %s" % error, file=sys.stderr)
        return 2
    registry_errors = prompt_registry.check_registry(repo_root)
    if registry_errors:
        for error in registry_errors:
            print("FAIL: %s" % error, file=sys.stderr)
        return 2

    os.makedirs(runs_dir, exist_ok=True)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    registered_schedule = None
    if os.path.isfile(schedule_path):
        registered_schedule = load_json(schedule_path)
        if not isinstance(registered_schedule, dict) or registered_schedule.get("entries") != schedule:
            if not args.limit_scheduled:
                print(
                    "error: %s already exists with a different schedule; refusing to "
                    "overwrite a pre-registered schedule" % schedule_path,
                    file=sys.stderr,
                )
                return 2
    if registered_schedule is None:
        write_json(
            schedule_path,
            {
                "schema_version": 1,
                "trial_id": "verify-inside-loop",
                "generated_at_utc": utc_now(),
                "registered_before_runs": True,
                "runs_per_task_per_arm": RUNS_PER_TASK_PER_ARM,
                "scheduled_runs": len(schedule),
                "interleaving": (
                    "Five blocks of nine runs; each block is a rotated Latin square "
                    "covering every task x arm combination exactly once."
                ),
                "entries": schedule,
            },
        )

    probe = None
    if os.path.isfile(probe_path) and os.path.isfile(protocol_path):
        probe = load_json(probe_path)
    if not isinstance(probe, dict) or probe.get("passed") is not True:
        try:
            probe = run_probe(probe_path)
        except Exception as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 2
        print(
            json.dumps(
                {
                    "event": "isolation_probe",
                    "passed": probe.get("passed"),
                    "mechanism": probe.get("mechanism"),
                }
            ),
            flush=True,
        )

    if not os.path.isfile(protocol_path):
        protocol = build_protocol(
            repo_root,
            manifest_path,
            entries,
            schedule_path,
            schedule,
            PRE_REGISTERED_CONFIG,
            args.max_total_cost,
            args.max_total_wall_seconds,
            probe,
            probe_path,
        )
        protocol["limit_scheduled_test_override"] = args.limit_scheduled or None
        write_json(protocol_path, protocol)
        print(
            json.dumps(
                {
                    "event": "protocol_registered",
                    "protocol": protocol_path,
                    "schedule": schedule_path,
                    "scheduled_runs": len(schedule),
                }
            ),
            flush=True,
        )
    else:
        protocol = load_json(protocol_path) or {}
        protocol_schedule = load_json(schedule_path) or {}
        if (
            not args.limit_scheduled
            and protocol.get("schedule_sha256") not in (None, sha256_file(schedule_path))
        ):
            print("error: protocol schedule hash does not match schedule file", file=sys.stderr)
            return 2
        if protocol.get("prompt_registry", {}).get("registry_check_passed") is not True:
            print("error: registered protocol prompt registry check did not pass", file=sys.stderr)
            return 2

    existing_log = read_log(log_path)
    log_by_id = {entry["run_id"]: entry for entry in existing_log}
    total_cost, total_wall, _archived_runs = archived_totals(runs_dir)
    budget_stop = None
    scratch_root = tempfile.mkdtemp(prefix="trial-verify-inside-loop-")
    task_results = []
    try:
        for entry in schedule:
            existing = log_by_id.get(entry["run_id"])
            artifacts_dir = os.path.join(runs_dir, entry["run_id"], "artifacts")
            if existing is not None and os.path.isdir(artifacts_dir):
                task_results.append(existing)
                continue
            reason = budget_stop_reason(
                total_cost, total_wall, args.max_total_cost, args.max_total_wall_seconds
            )
            if reason:
                budget_stop = reason
                break
            task_entry = tasks_by_id[entry["task_id"]]
            logged = execute_run(
                entry,
                task_entry["path"],
                runs_dir,
                scratch_root,
                task_entry=task_entry,
                claude_bin=args.claude_bin,
            )
            cost_value = logged.get("cost_usd")
            wall_value = logged.get("wall_seconds")
            if isinstance(cost_value, (int, float)) and not isinstance(cost_value, bool):
                total_cost += float(cost_value)
            if isinstance(wall_value, (int, float)) and not isinstance(wall_value, bool):
                total_wall += float(wall_value)
            total_cost = round(total_cost, 6)
            total_wall = round(total_wall, 3)
            logged["cumulative_cost_usd"] = total_cost
            logged["cumulative_wall_seconds"] = total_wall
            append_log(log_path, logged)
            log_by_id[logged["run_id"]] = logged
            task_results.append(logged)
            print(json.dumps(logged, ensure_ascii=False), flush=True)
            if total_cost > args.max_total_cost or total_wall > args.max_total_wall_seconds:
                budget_stop = (
                    "hard cap exceeded after %s: cost $%.6f/$%.2f, wall %.1f/%.1f s"
                    % (
                        logged["run_id"],
                        total_cost,
                        args.max_total_cost,
                        total_wall,
                        args.max_total_wall_seconds,
                    )
                )
                break

        # Explicit replacement runs for any task x arm cell below 5 valid runs.
        if not budget_stop and not args.limit_scheduled:
            valid_counts = cell_valid_counts(runs_dir)
            replacement_attempts = {}
            for logged in list(log_by_id.values()):
                if logged.get("replacement") and logged.get("replaces_cell"):
                    replacement_attempts[logged["replaces_cell"]] = (
                        replacement_attempts.get(logged["replaces_cell"], 0) + 1
                    )
            for task_id in task_ids:
                for arm in ARMS:
                    cell = "%s/%s" % (task_id, arm)
                    attempts = replacement_attempts.get(cell, 0)
                    while (
                        valid_counts.get((task_id, arm), 0) < RUNS_PER_TASK_PER_ARM
                        and attempts < MAX_REPLACEMENT_ATTEMPTS
                    ):
                        reason = budget_stop_reason(
                            total_cost,
                            total_wall,
                            args.max_total_cost,
                            args.max_total_wall_seconds,
                        )
                        if reason:
                            budget_stop = reason
                            break
                        next_number = next_run_number(runs_dir, log_by_id.keys())
                        entry = {
                            "run_id": "trial-%03d" % next_number,
                            "task_id": task_id,
                            "arm": arm,
                            "replacement": True,
                            "replaces_cell": cell,
                            "replacement_attempt": attempts + 1,
                        }
                        task_entry = tasks_by_id[task_id]
                        logged = execute_run(
                            entry,
                            task_entry["path"],
                            runs_dir,
                            scratch_root,
                            task_entry=task_entry,
                            claude_bin=args.claude_bin,
                        )
                        cost_value = logged.get("cost_usd")
                        wall_value = logged.get("wall_seconds")
                        if isinstance(cost_value, (int, float)) and not isinstance(cost_value, bool):
                            total_cost += float(cost_value)
                        if isinstance(wall_value, (int, float)) and not isinstance(wall_value, bool):
                            total_wall += float(wall_value)
                        total_cost = round(total_cost, 6)
                        total_wall = round(total_wall, 3)
                        logged["cumulative_cost_usd"] = total_cost
                        logged["cumulative_wall_seconds"] = total_wall
                        append_log(log_path, logged)
                        log_by_id[logged["run_id"]] = logged
                        task_results.append(logged)
                        print(json.dumps(logged, ensure_ascii=False), flush=True)
                        attempts += 1
                        if logged.get("valid"):
                            valid_counts[(task_id, arm)] = (
                                valid_counts.get((task_id, arm), 0) + 1
                            )
                        if (
                            total_cost > args.max_total_cost
                            or total_wall > args.max_total_wall_seconds
                        ):
                            budget_stop = (
                                "hard cap exceeded after %s: cost $%.6f/$%.2f, wall %.1f/%.1f s"
                                % (
                                    logged["run_id"],
                                    total_cost,
                                    args.max_total_cost,
                                    total_wall,
                                    args.max_total_wall_seconds,
                                )
                            )
                            break
                    if budget_stop:
                        break
                if budget_stop:
                    break
    finally:
        shutil.rmtree(scratch_root, ignore_errors=True)

    out_dir = os.path.dirname(protocol_path)
    compare_path = os.path.join(HARNESS_DIR, "compare.py")
    completed = subprocess.run(
        [
            sys.executable,
            compare_path,
            "--runs-dir",
            runs_dir,
            "--out-dir",
            out_dir,
        ],
        cwd=REPO_ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=300,
    )
    with open(os.path.join(out_dir, "compare.stdout.log"), "w", encoding="utf-8") as handle:
        handle.write(completed.stdout or "")
    with open(os.path.join(out_dir, "compare.stderr.log"), "w", encoding="utf-8") as handle:
        handle.write(completed.stderr or "")
    comparison_doc = load_json(os.path.join(out_dir, "comparison.json")) or {}
    final_cost, final_wall, archived_runs = archived_totals(runs_dir)
    result = {
        "completed": budget_stop is None,
        "budget_stop": budget_stop,
        "runs_dir": runs_dir,
        "log": log_path,
        "runs_attempted": len(task_results),
        "archived_runs": archived_runs,
        "replacement_runs": [
            entry["run_id"] for entry in task_results if entry.get("replacement")
        ],
        "totals": {
            "provider_reported_cost_usd": final_cost,
            "agent_wall_seconds": final_wall,
        },
        "comparison_returncode": completed.returncode,
        "harness_verdict": comparison_doc.get("harness_verdict"),
        "method_verdict": comparison_doc.get("method_verdict"),
    }
    print(json.dumps({"event": "trial_suite_summary", "result": result}, ensure_ascii=False))
    if budget_stop:
        print("error: %s" % budget_stop, file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
