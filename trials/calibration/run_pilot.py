#!/usr/bin/env python3
"""Run the baseline calibration pilot through the real isolated harness.

For each candidate task under trials/tasks/ (or the requested --task ids), runs
the baseline arm `--runs-per-task` times (default 3) using the harness defaults:
deepseek-flash, effort high, tools Bash/Edit/Read/Write, timeout 240 s, max
budget $2/run, namespace isolation enabled. Only the run artifacts directory
(and the sealed arm map) are copied into the calibration runs directory; the
throwaway sandbox copy is removed with the scratch directory.

INCONCLUSIVE runs are recorded as attrition and replaced by an extra run up to
2 extra attempts per task, so each candidate reaches the required number of
valid baseline runs. The script stops before launching another run if the
archived provider-reported cost reaches --max-total-cost or the archived agent
wall time reaches --max-total-wall-seconds.

Usage:
    python3 trials/calibration/run_pilot.py
    python3 trials/calibration/run_pilot.py --task rate-limit --runs-per-task 3
"""

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
HARNESS_DIR = os.path.join(REPO_ROOT, "trials", "harness")
DEFAULT_RUNS_DIR = os.path.join(REPO_ROOT, "trials", "calibration", "runs")
DEFAULT_LOG = os.path.join(REPO_ROOT, "trials", "calibration", "run_log.jsonl")
DEFAULT_PROBE = os.path.join(REPO_ROOT, "trials", "calibration", "isolation_probe.json")
DEFAULT_MAX_TOTAL_COST = 10.0
DEFAULT_MAX_TOTAL_WALL_SECONDS = 45 * 60
DEFAULT_RUNS_PER_TASK = 3
DETERMINATE = ("VERIFIED", "NOT VERIFIED")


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


def archived_runs(runs_dir):
    """Return {run_id: arm_map_entry} and per-run artifact summaries."""
    arm_map_path = os.path.join(runs_dir, "arm-map.json")
    arm_map_data = load_json(arm_map_path)
    entries = None
    if isinstance(arm_map_data, dict):
        if isinstance(arm_map_data.get("runs"), dict):
            entries = arm_map_data["runs"]
        else:
            entries = arm_map_data
    runs = {}
    if isinstance(entries, dict):
        for run_id, entry in entries.items():
            if not isinstance(entry, dict):
                continue
            artifacts = os.path.join(runs_dir, run_id, "artifacts")
            record = load_json(os.path.join(artifacts, "record.json")) or {}
            verdict = load_json(os.path.join(artifacts, "verdict.json")) or {}
            timing = record.get("timing", {}) or {}
            usage = record.get("usage", {}) or {}
            runs[run_id] = {
                "arm": entry.get("arm"),
                "task_id": entry.get("task_id"),
                "sealed_at_utc": entry.get("sealed_at_utc"),
                "verdict": verdict.get("verdict"),
                "harness_error": (record.get("isolation") or {}).get("entry_error"),
                "wall_seconds": timing.get("wall_seconds_measured"),
                "cost_usd": usage.get("total_cost_usd_reported"),
                "record": record,
                "verdict_doc": verdict,
            }
    return runs


def totals_from_runs(runs):
    cost = 0.0
    wall = 0.0
    for run in runs.values():
        value = run.get("cost_usd")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            cost += float(value)
        value = run.get("wall_seconds")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            wall += float(value)
    return round(cost, 6), round(wall, 3)


def is_valid_run(run):
    return run.get("verdict") in DETERMINATE and not run.get("harness_error")


def merge_arm_map_entry(runs_dir, run_id, entry):
    arm_map_path = os.path.join(runs_dir, "arm-map.json")
    existing = load_json(arm_map_path)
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
        arm_map_path,
        {"schema_version": 1, "sealed_after_agent_exit": True, "runs": runs},
    )


def next_run_number(runs_dir, existing_ids):
    highest = 0
    for run_id in existing_ids:
        if run_id.startswith("cal-"):
            suffix = run_id[4:]
            if suffix.isdigit():
                highest = max(highest, int(suffix))
    if os.path.isdir(runs_dir):
        for name in os.listdir(runs_dir):
            if name.startswith("cal-") and name[4:].isdigit():
                highest = max(highest, int(name[4:]))
    return highest + 1


def run_probe(probe_path):
    command = [
        sys.executable,
        os.path.join(HARNESS_DIR, "probe_isolation.py"),
        "--out",
        probe_path,
    ]
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if completed.returncode != 0:
        raise RuntimeError(
            "isolation probe failed (exit %s): %s %s"
            % (completed.returncode, completed.stdout[-1500:], completed.stderr[-1500:])
        )
    result = load_json(probe_path)
    if not isinstance(result, dict) or result.get("passed") is not True:
        raise RuntimeError("isolation probe did not report passed=true")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=REPO_ROOT)
    parser.add_argument("--runs-dir", default=DEFAULT_RUNS_DIR)
    parser.add_argument("--log", default=DEFAULT_LOG)
    parser.add_argument("--probe-out", default=DEFAULT_PROBE)
    parser.add_argument("--runs-per-task", type=int, default=DEFAULT_RUNS_PER_TASK)
    parser.add_argument("--task", action="append", default=None)
    parser.add_argument("--max-total-cost", type=float, default=DEFAULT_MAX_TOTAL_COST)
    parser.add_argument(
        "--max-total-wall-seconds", type=float, default=DEFAULT_MAX_TOTAL_WALL_SECONDS
    )
    args = parser.parse_args(argv)
    repo_root = os.path.abspath(args.repo_root)
    runs_dir = os.path.abspath(args.runs_dir)
    tasks_root = os.path.join(repo_root, "trials", "tasks")
    task_ids = sorted(
        name
        for name in os.listdir(tasks_root)
        if os.path.isdir(os.path.join(tasks_root, name))
    )
    if args.task:
        unknown = [task_id for task_id in args.task if task_id not in task_ids]
        if unknown:
            print("unknown task ids: %s" % ", ".join(unknown), file=sys.stderr)
            return 2
        task_ids = list(args.task)
    os.makedirs(runs_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
    probe = run_probe(args.probe_out)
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

    runs = archived_runs(runs_dir)
    total_cost, total_wall = totals_from_runs(runs)
    next_number = next_run_number(runs_dir, runs.keys())
    scratch_root = tempfile.mkdtemp(prefix="trial-pilot-")
    run_trial_path = os.path.join(HARNESS_DIR, "run_trial.py")
    budget_stop = None
    task_results = {}
    try:
        for task_id in task_ids:
            task_dir = os.path.join(tasks_root, task_id)
            baseline_runs = [
                run
                for run in runs.values()
                if run.get("task_id") == task_id and run.get("arm") == "baseline"
            ]
            valid_count = sum(1 for run in baseline_runs if is_valid_run(run))
            existing_attempts = len(baseline_runs)
            attempts = 0
            max_attempts = args.runs_per_task + 2
            while valid_count < args.runs_per_task:
                if total_cost >= args.max_total_cost or total_wall >= args.max_total_wall_seconds:
                    budget_stop = (
                        "budget limit reached before %s: cost %.6f/%.2f, wall %.1f/%.1f s"
                        % (
                            task_id,
                            total_cost,
                            args.max_total_cost,
                            total_wall,
                            args.max_total_wall_seconds,
                        )
                    )
                    break
                if attempts >= max_attempts:
                    budget_stop = "task %s did not reach %d valid runs after %d attempts" % (
                        task_id,
                        args.runs_per_task,
                        attempts,
                    )
                    break
                run_id = "cal-%02d" % next_number
                next_number += 1
                attempts += 1
                replacement = existing_attempts + attempts > args.runs_per_task
                command = [
                    sys.executable,
                    run_trial_path,
                    "--run-id",
                    run_id,
                    "--arm",
                    "baseline",
                    "--task",
                    task_dir,
                    "--runs-dir",
                    scratch_root,
                ]
                started_at = utc_now()
                completed = subprocess.run(
                    command,
                    cwd=repo_root,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=1000,
                )
                ended_at = utc_now()
                scratch_run = os.path.join(scratch_root, run_id)
                target_artifacts = os.path.join(runs_dir, run_id, "artifacts")
                if os.path.isdir(os.path.join(scratch_run, "artifacts")):
                    if os.path.isdir(os.path.join(runs_dir, run_id)):
                        shutil.rmtree(os.path.join(runs_dir, run_id))
                    shutil.copytree(
                        os.path.join(scratch_run, "artifacts"), target_artifacts
                    )
                scratch_map = load_json(os.path.join(scratch_root, "arm-map.json")) or {}
                scratch_runs = scratch_map.get("runs", {}) if isinstance(scratch_map, dict) else {}
                arm_entry = scratch_runs.get(run_id) if isinstance(scratch_runs, dict) else None
                if isinstance(arm_entry, dict):
                    merge_arm_map_entry(runs_dir, run_id, arm_entry)
                record = load_json(os.path.join(target_artifacts, "record.json")) or {}
                verdict_doc = load_json(os.path.join(target_artifacts, "verdict.json")) or {}
                timing = record.get("timing", {}) or {}
                usage = record.get("usage", {}) or {}
                verdict_value = verdict_doc.get("verdict")
                harness_error = None
                if completed.returncode != 0:
                    harness_error = "run_trial exited %s: %s" % (
                        completed.returncode,
                        (completed.stderr or "")[-1000:],
                    )
                elif isinstance(record, dict):
                    harness_error = (record.get("isolation") or {}).get("entry_error")
                valid = verdict_value in DETERMINATE and not harness_error
                run_info = {
                    "run_id": run_id,
                    "task_id": task_id,
                    "arm": "baseline",
                    "attempt": attempts,
                    "replacement": replacement,
                    "valid": valid,
                    "verdict": verdict_value,
                    "harness_error": harness_error,
                    "wall_seconds": timing.get("wall_seconds_measured"),
                    "cost_usd": usage.get("total_cost_usd_reported"),
                    "num_turns": timing.get("num_turns"),
                    "verification_command_count": (
                        record.get("process_metrics", {}) or {}
                    ).get("verification_command_count"),
                    "ui_capture_files": (record.get("ui_capture") or {}).get("files", []),
                    "started_at_utc": started_at,
                    "ended_at_utc": ended_at,
                    "command": command,
                }
                with open(args.log, "a", encoding="utf-8") as handle:
                    handle.write(json.dumps(run_info, ensure_ascii=False, sort_keys=True) + "\n")
                print(json.dumps(run_info, ensure_ascii=False), flush=True)
                cost_value = usage.get("total_cost_usd_reported")
                if isinstance(cost_value, (int, float)) and not isinstance(cost_value, bool):
                    total_cost += float(cost_value)
                wall_value = timing.get("wall_seconds_measured")
                if isinstance(wall_value, (int, float)) and not isinstance(wall_value, bool):
                    total_wall += float(wall_value)
                total_cost = round(total_cost, 6)
                total_wall = round(total_wall, 3)
                if valid:
                    valid_count += 1
                runs[run_id] = {
                    "arm": "baseline",
                    "task_id": task_id,
                    "verdict": verdict_value,
                    "harness_error": harness_error,
                    "wall_seconds": wall_value,
                    "cost_usd": cost_value,
                }
                if total_cost > args.max_total_cost or total_wall > args.max_total_wall_seconds:
                    budget_stop = (
                        "budget exceeded after %s: cost %.6f/%.2f, wall %.1f/%.1f s"
                        % (
                            run_id,
                            total_cost,
                            args.max_total_cost,
                            total_wall,
                            args.max_total_wall_seconds,
                        )
                    )
                    break
            task_results[task_id] = {
                "valid_baseline_runs": valid_count,
                "attempts": attempts,
                "reached_required": valid_count >= args.runs_per_task,
            }
            if budget_stop:
                break
    finally:
        shutil.rmtree(scratch_root, ignore_errors=True)

    result = {
        "completed": budget_stop is None,
        "budget_stop": budget_stop,
        "runs_per_task": args.runs_per_task,
        "max_total_cost": args.max_total_cost,
        "max_total_wall_seconds": args.max_total_wall_seconds,
        "totals": {
            "provider_reported_cost_usd": total_cost,
            "agent_wall_seconds": total_wall,
        },
        "tasks": task_results,
    }
    print(json.dumps({"event": "pilot_summary", "result": result}, ensure_ascii=False))
    if budget_stop:
        print("error: %s" % budget_stop, file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
