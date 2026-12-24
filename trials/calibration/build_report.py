#!/usr/bin/env python3
"""Aggregate baseline calibration artifacts, select 3 tasks, write the report.

Reads the archived runs under trials/calibration/runs/ (sealed arm-map plus
per-run artifacts/record.json and artifacts/verdict.json), recomputes baseline
pass rates, applies the pre-registered selection rule, and writes:

    trials/calibration/summary.json
    trials/calibration/calibration.md
    trials/manifest.yaml        (with --write-manifest)
    trials/calibration/frozen.json (with --freeze)

Selection rule (fixed before the pilot):
- band: baseline pass rate in [0.20, 0.80] over runs_per_task valid baseline runs;
- eligible: candidate with all required valid runs and rate in band;
- at most one UI/browser task is selected; if several UI candidates are eligible
  pick the rate closest to 0.5 (tie: task id ascending);
- remaining slots are filled from eligible non-UI tasks by |rate - 0.5| then id;
- if fewer than 3 candidates are eligible the report fails (exit 1) and does not
  write the manifest; add candidate tasks and re-calibrate.

Usage:
    python3 trials/calibration/build_report.py
    python3 trials/calibration/build_report.py --write-manifest --freeze
"""

import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
HARNESS_DIR = os.path.join(REPO_ROOT, "trials", "harness")
for path in (HARNESS_DIR, HERE):
    if path not in sys.path:
        sys.path.insert(0, path)

import compare  # noqa: E402
import freeze  # noqa: E402
from task import load_task  # noqa: E402

DEFAULT_RUNS_DIR = os.path.join(HERE, "runs")
DEFAULT_SUMMARY = os.path.join(HERE, "summary.json")
DEFAULT_REPORT = os.path.join(HERE, "calibration.md")
DEFAULT_MANIFEST = os.path.join(REPO_ROOT, "trials", "manifest.yaml")
DEFAULT_FROZEN = os.path.join(HERE, "frozen.json")
RUNS_PER_TASK = 3
BAND_LOW = 0.2
BAND_HIGH = 0.8
MAX_TOTAL_COST_USD = 10.0
MAX_TOTAL_WALL_SECONDS = 45 * 60
SELECTION_RULE = {
    "runs_per_task": RUNS_PER_TASK,
    "difficulty_band_inclusive": [BAND_LOW, BAND_HIGH],
    "rate_definition": "VERIFIED / valid baseline runs (INCONCLUSIVE runs are attrition and are replaced)",
    "ui_rule": (
        "select at most one UI/browser task; among eligible UI candidates pick the rate "
        "closest to 0.5, tie-break task id ascending"
    ),
    "fill_rule": (
        "fill remaining slots from eligible non-UI tasks ordered by |rate - 0.5| then id; "
        "if still short use remaining eligible UI candidates"
    ),
    "required": "exactly 3 selected tasks, at least 1 UI/browser task, all selected in band",
}


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def png_signature_ok(path):
    try:
        with open(path, "rb") as handle:
            return handle.read(8) == b"\x89PNG\r\n\x1a\n"
    except OSError:
        return False


SUPERSEDED_REASONS = {
    "json-patch-round1": (
        "hidden suite extended with move-to-root coverage (move is remove+add; destination "
        "'' replaces the document); earlier 3 baseline runs predate that hidden file"
    ),
    "ui-expense-round1": (
        "hidden suite extended with an exact stored-date format check; earlier 3 baseline "
        "runs predate that hidden file"
    ),
    "ui-task-board-round1": (
        "hidden suite extended with new-id = max(existing ids)+1 after deleting the highest "
        "id; earlier 3 baseline runs predate that hidden file"
    ),
}


def collect_superseded(repo_root=REPO_ROOT):
    root = os.path.join(os.path.abspath(repo_root), "trials", "calibration", "superseded")
    entries = []
    if not os.path.isdir(root):
        return entries
    for name in sorted(os.listdir(root)):
        directory = os.path.join(root, name)
        if not os.path.isdir(directory):
            continue
        run_ids = []
        task_ids = set()
        cost = 0.0
        wall = 0.0
        for current, _dirnames, filenames in os.walk(directory):
            if "record.json" in filenames and os.path.basename(current) == "artifacts":
                run_dir = os.path.dirname(current)
                run_ids.append(os.path.basename(run_dir))
                record = load_json(os.path.join(current, "record.json")) or {}
                task_ids.add(record.get("task_id"))
                value = (record.get("usage") or {}).get("total_cost_usd_reported")
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    cost += float(value)
                value = (record.get("timing") or {}).get("wall_seconds_measured")
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    wall += float(value)
        entries.append(
            {
                "dir": os.path.relpath(directory, repo_root).replace(os.sep, "/"),
                "run_ids": sorted(run_ids),
                "runs": len(run_ids),
                "task_ids": sorted(task_id for task_id in task_ids if task_id),
                "provider_reported_cost_usd": round(cost, 6),
                "agent_wall_seconds": round(wall, 3),
                "reason": SUPERSEDED_REASONS.get(name, "superseded calibration iteration"),
            }
        )
    return entries


def task_kind(task):
    return "ui_browser" if task.capture_command else "python_stdlib"


def load_candidates(tasks_root):
    candidates = []
    for task_id in sorted(os.listdir(tasks_root)):
        task_dir = os.path.join(tasks_root, task_id)
        if not os.path.isdir(task_dir):
            continue
        task = load_task(task_dir)
        candidates.append(
            {
                "id": task.task_id,
                "path": os.path.relpath(task_dir, REPO_ROOT).replace(os.sep, "/"),
                "task_dir": task_dir,
                "kind": task_kind(task),
            }
        )
    return candidates


def collect_runs(runs_dir):
    arm_map = compare.load_arm_map(os.path.join(runs_dir, "arm-map.json"))
    runs = []
    if not os.path.isdir(runs_dir):
        return runs, arm_map
    for entry in sorted(os.listdir(runs_dir)):
        run_dir = os.path.join(runs_dir, entry)
        if not os.path.isdir(run_dir) or not os.path.isdir(os.path.join(run_dir, "artifacts")):
            continue
        arm_entry = arm_map.get(entry) or {}
        summary = compare.summarize_run(entry, run_dir, arm_entry)
        artifacts = os.path.join(run_dir, "artifacts")
        record = load_json(os.path.join(artifacts, "record.json")) or {}
        verdict_doc = load_json(os.path.join(artifacts, "verdict.json")) or {}
        summary["record_path"] = os.path.relpath(
            os.path.join(artifacts, "record.json"), REPO_ROOT
        ).replace(os.sep, "/")
        summary["verdict_path"] = os.path.relpath(
            os.path.join(artifacts, "verdict.json"), REPO_ROOT
        ).replace(os.sep, "/")
        summary["record"] = record
        summary["verdict_doc"] = verdict_doc
        summary["num_turns"] = (record.get("timing") or {}).get("num_turns")
        summary["ui_capture_files"] = (record.get("ui_capture") or {}).get("files", [])
        summary["ui_capture_pngs"] = [
            relative
            for relative in summary["ui_capture_files"]
            if relative.endswith(".png")
        ]
        summary["ui_screenshots_valid"] = all(
            png_signature_ok(os.path.join(artifacts, relative))
            for relative in summary["ui_capture_pngs"]
        )
        isolation = record.get("isolation") or {}
        summary["isolation_mechanism"] = isolation.get("mechanism")
        summary["isolation_namespaces"] = isolation.get("namespaces")
        summary["isolation_on"] = bool(
            isinstance(isolation.get("mechanism"), str)
            and "unshare" in isolation.get("mechanism", "")
            and set(isolation.get("namespaces") or []) >= {"user", "mount", "net", "pid"}
        )
        config = record.get("config") or {}
        summary["config_protocol"] = {
            "model_requested": config.get("model_requested"),
            "model_reported_init": config.get("model_reported_init"),
            "effort": config.get("effort"),
            "tools_allowed": config.get("tools_allowed"),
            "timeout_seconds": config.get("timeout_seconds"),
            "max_budget_usd": config.get("max_budget_usd"),
            "permission_mode": config.get("permission_mode"),
            "config_file": config.get("config_file"),
        }
        runs.append(summary)
    return runs, arm_map


def select_candidates(candidate_stats):
    eligible = [
        candidate
        for candidate in candidate_stats
        if candidate["calibration_valid"] and candidate["in_band"]
    ]
    ui_eligible = sorted(
        [candidate for candidate in eligible if candidate["kind"] == "ui_browser"],
        key=lambda candidate: (abs(candidate["baseline_pass_rate"] - 0.5), candidate["id"]),
    )
    non_ui = sorted(
        [candidate for candidate in eligible if candidate["kind"] != "ui_browser"],
        key=lambda candidate: (abs(candidate["baseline_pass_rate"] - 0.5), candidate["id"]),
    )
    selected = []
    if ui_eligible:
        selected.append(ui_eligible[0]["id"])
    for candidate in non_ui:
        if len(selected) >= 3:
            break
        selected.append(candidate["id"])
    for candidate in ui_eligible[1:]:
        if len(selected) >= 3:
            break
        selected.append(candidate["id"])
    return selected


def build_summary(runs_dir, repo_root=REPO_ROOT):
    tasks_root = os.path.join(os.path.abspath(repo_root), "trials", "tasks")
    candidates = load_candidates(tasks_root)
    runs, arm_map = collect_runs(runs_dir)
    baseline_runs = [run for run in runs if run.get("arm") == "baseline"]
    runs_by_task = {}
    for run in baseline_runs:
        runs_by_task.setdefault(run["task_id"], []).append(run)

    total_cost = 0.0
    total_wall = 0.0
    total_input = 0
    total_output = 0
    total_cache_read = 0
    total_cache_creation = 0
    for run in runs:
        cost = run["usage"].get("total_cost_usd_reported")
        if isinstance(cost, (int, float)) and not isinstance(cost, bool):
            total_cost += float(cost)
        wall = run["timing"].get("wall_seconds_measured")
        if isinstance(wall, (int, float)) and not isinstance(wall, bool):
            total_wall += float(wall)
        for key, target in (
            ("input_tokens", "input"),
            ("output_tokens", "output"),
            ("cache_read_input_tokens", "cache_read"),
            ("cache_creation_input_tokens", "cache_creation"),
        ):
            value = run["usage"].get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                if target == "input":
                    total_input += int(value)
                elif target == "output":
                    total_output += int(value)
                elif target == "cache_read":
                    total_cache_read += int(value)
                else:
                    total_cache_creation += int(value)

    candidate_stats = []
    for candidate in candidates:
        task_runs = sorted(
            runs_by_task.get(candidate["id"], []), key=lambda run: run["run_id"]
        )
        stats = compare.arm_stats(task_runs)
        valid = stats["valid_runs"]
        verified = stats["verified"]
        rate = stats["pass_rate"]
        calibration_valid = valid == RUNS_PER_TASK and valid > 0
        in_band = bool(
            calibration_valid and rate is not None and BAND_LOW <= rate <= BAND_HIGH
        )
        seed_commits = sorted(
            {
                run["record"].get("seed_commit")
                for run in task_runs
                if run["record"].get("seed_commit")
            }
        )
        seed_trees = sorted(
            {
                run["record"].get("seed_tree_sha256")
                for run in task_runs
                if run["record"].get("seed_tree_sha256")
            }
        )
        entry = {
            "id": candidate["id"],
            "path": candidate["path"],
            "kind": candidate["kind"],
            "runs": [
                {
                    "run_id": run["run_id"],
                    "verdict": run["verdict"],
                    "valid": run["valid"],
                    "invalid_reasons": run["invalid_reasons"],
                    "hidden_tests_pass": run["outcome"].get("hidden_tests_pass"),
                    "existing_tests_pass": run["outcome"].get("existing_tests_pass"),
                    "protected_files_intact": run["outcome"].get("protected_files_intact"),
                    "diff_nonempty": run["outcome"].get("diff_nonempty"),
                    "verification_command_count": run["process"].get(
                        "verification_command_count"
                    ),
                    "num_turns": run["num_turns"],
                    "wall_seconds": run["timing"].get("wall_seconds_measured"),
                    "cost_usd": run["usage"].get("total_cost_usd_reported"),
                    "ui_capture_files": run["ui_capture_files"],
                    "ui_screenshots_valid": run["ui_screenshots_valid"],
                    "record_path": run["record_path"],
                    "verdict_path": run["verdict_path"],
                }
                for run in task_runs
            ],
            "runs_total": stats["runs_total"],
            "valid_runs": valid,
            "invalid_runs": stats["invalid_runs"],
            "verified": verified,
            "baseline_pass_rate": rate,
            "pass_rate_ci95_wilson": stats["pass_rate_ci95_wilson"],
            "baseline_verified": verified,
            "baseline_valid_runs": valid,
            "calibration_valid": calibration_valid,
            "in_band": in_band,
            "seed_commits": seed_commits,
            "seed_tree_sha256": seed_trees,
            "cost_time": stats["cost_time"],
        }
        candidate_stats.append(entry)

    for candidate in candidate_stats:
        candidate["in_band"] = bool(
            candidate["calibration_valid"]
            and candidate["baseline_pass_rate"] is not None
            and BAND_LOW <= candidate["baseline_pass_rate"] <= BAND_HIGH
        )

    selected_ids = select_candidates(candidate_stats)
    selection_complete = len(selected_ids) == 3 and any(
        candidate["id"] in selected_ids and candidate["kind"] == "ui_browser"
        for candidate in candidate_stats
    )
    for candidate in candidate_stats:
        rate = candidate["baseline_pass_rate"]
        verified = candidate["verified"]
        valid = candidate["valid_runs"]
        if candidate["id"] in selected_ids:
            candidate["status"] = "selected"
            candidate["reason"] = (
                "selected: baseline pass rate %.4f (%d/%d valid) within [%.2f, %.2f]"
                % (rate, verified, valid, BAND_LOW, BAND_HIGH)
            )
        elif not candidate["calibration_valid"]:
            candidate["status"] = "rejected"
            candidate["reason"] = (
                "invalid calibration: %d valid baseline run(s) of %d required (attrition recorded)"
                % (valid, RUNS_PER_TASK)
            )
        elif rate is not None and rate > BAND_HIGH:
            candidate["status"] = "rejected"
            candidate["reason"] = (
                "ceiling: baseline pass rate %.4f (%d/%d) is above the %.2f upper bound"
                % (rate, verified, valid, BAND_HIGH)
            )
        elif rate is not None and rate < BAND_LOW:
            candidate["status"] = "rejected"
            candidate["reason"] = (
                "floor: baseline pass rate %.4f (%d/%d) is below the %.2f lower bound"
                % (rate, verified, valid, BAND_LOW)
            )
        else:
            candidate["status"] = "rejected"
            candidate["reason"] = (
                "in band (%.4f) but not selected by the pre-registered rule; selected: %s"
                % (rate, ", ".join(selected_ids))
            )

    protocol_configs = [
        run["config_protocol"]
        for run in runs
        if run.get("config_protocol")
    ]
    protocol_consistent = bool(protocol_configs) and all(
        config == protocol_configs[0] for config in protocol_configs
    )
    isolation_all = bool(runs) and all(run["isolation_on"] for run in runs)
    screenshot_ok = all(
        run["ui_screenshots_valid"] for run in runs if run["task_id"] in {
            candidate["id"] for candidate in candidates if candidate["kind"] == "ui_browser"
        }
    )
    superseded = collect_superseded(repo_root)
    superseded_cost = round(
        sum(entry["provider_reported_cost_usd"] for entry in superseded), 6
    )
    superseded_wall = round(sum(entry["agent_wall_seconds"] for entry in superseded), 3)
    all_rounds_cost = round(total_cost + superseded_cost, 6)
    all_rounds_wall = round(total_wall + superseded_wall, 3)
    all_rounds_runs = len(runs) + sum(entry["runs"] for entry in superseded)

    summary = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "mode": "baseline calibration pilot",
        "runs_dir": os.path.relpath(os.path.abspath(runs_dir), REPO_ROOT).replace(os.sep, "/"),
        "arm_map": os.path.relpath(
            os.path.join(os.path.abspath(runs_dir), "arm-map.json"), REPO_ROOT
        ).replace(os.sep, "/"),
        "protocol": {
            "arm": "baseline",
            "runs_per_task": RUNS_PER_TASK,
            "harness_defaults": {
                "model": "deepseek-flash",
                "effort": "high",
                "tools": ["Bash", "Edit", "Read", "Write"],
                "timeout_seconds": 240,
                "max_budget_usd": 2.0,
            },
            "observed_config": protocol_configs[0] if protocol_configs else None,
            "config_consistent_across_runs": protocol_consistent,
            "isolation_enabled_on_all_runs": isolation_all,
            "attrition_policy": (
                "INCONCLUSIVE baseline runs are recorded as attrition and replaced by one extra "
                "baseline run so each candidate has 3 valid runs; replacements are flagged in "
                "trials/calibration/run_log.jsonl"
            ),
        },
        "selection_rule": SELECTION_RULE,
        "difficulty_band": [BAND_LOW, BAND_HIGH],
        "candidates": candidate_stats,
        "selected": selected_ids,
        "selection_complete": selection_complete,
        "selected_tasks": [
            {
                "id": candidate["id"],
                "path": candidate["path"],
                "kind": candidate["kind"],
                "baseline_pass_rate": candidate["baseline_pass_rate"],
                "baseline_verified": candidate["verified"],
                "baseline_valid_runs": candidate["valid_runs"],
                "seed_commit": candidate["seed_commits"][0]
                if candidate["seed_commits"]
                else None,
            }
            for candidate in candidate_stats
            if candidate["id"] in selected_ids
        ],
        "rejected": [
            {
                "id": candidate["id"],
                "path": candidate["path"],
                "kind": candidate["kind"],
                "baseline_pass_rate": candidate["baseline_pass_rate"],
                "baseline_verified": candidate["verified"],
                "baseline_valid_runs": candidate["valid_runs"],
                "reason": candidate["reason"],
            }
            for candidate in candidate_stats
            if candidate["status"] == "rejected"
        ],
        "totals": {
            "runs_total": len(runs),
            "valid_runs": sum(1 for run in runs if run["valid"]),
            "invalid_runs": sum(1 for run in runs if not run["valid"]),
            "provider_reported_cost_usd": round(total_cost, 6),
            "agent_wall_seconds": round(total_wall, 3),
            "agent_wall_minutes": round(total_wall / 60.0, 3),
            "max_cost_limit_usd": MAX_TOTAL_COST_USD,
            "max_wall_limit_seconds": MAX_TOTAL_WALL_SECONDS,
            "within_cost_limit": total_cost <= MAX_TOTAL_COST_USD,
            "within_wall_limit": total_wall <= MAX_TOTAL_WALL_SECONDS,
            "frozen_runs_provider_reported_cost_usd": round(total_cost, 6),
            "all_rounds": {
                "runs_total": all_rounds_runs,
                "provider_reported_cost_usd": all_rounds_cost,
                "agent_wall_seconds": all_rounds_wall,
                "within_cost_limit": all_rounds_cost <= MAX_TOTAL_COST_USD,
                "within_wall_limit": all_rounds_wall <= MAX_TOTAL_WALL_SECONDS,
                "note": (
                    "includes the superseded calibration-iteration runs archived under "
                    "trials/calibration/superseded/; superseded cost %s USD, wall %s s"
                    % (superseded_cost, superseded_wall)
                ),
            },
            "tokens": {
                "input": total_input,
                "output": total_output,
                "cache_read_input": total_cache_read,
                "cache_creation_input": total_cache_creation,
            },
            "cost_note": (
                "provider-reported total_cost_usd_reported summed from record.json; "
                "not independently verified"
            ),
        },
        "ui_screenshots_present_and_valid": screenshot_ok,
        "superseded_runs": superseded,
        "calibration_notes": [
            "Initial candidate suite (5): rate-limit, json-patch, slots, ui-cart, ui-inventory. "
            "Only ui-cart landed in the 20%-80% band (2/3); the other four were ceilings at 3/3.",
            "Because the initial suite was insufficient, supplemental candidates were added in "
            "further calibration rounds per the plan's supplement-and-recalibrate clause; the "
            "candidate suite is therefore larger than the original 4-6 target (see limits).",
            "Hidden suites for json-patch, ui-expense and ui-task-board were extended during "
            "calibration to cover additional task.md rules; their earlier runs are archived under "
            "trials/calibration/superseded/ and are excluded from the frozen-run pass-rate table.",
            "python-bundle (six-module combined task) failed its first baseline run at 231 s "
            "(NOT VERIFIED) and was not given further runs to stay inside the budget; it is "
            "recorded as rejected with invalid calibration (1 valid run of 3 required).",
            "Budget deviation: frozen calibration runs sum to $%.6f (within $%.2f), but all "
            "calibration runs including superseded rounds sum to $%.6f, $%.6f over the $10 line. "
            "The superseded hidden-suite iterations were not counted by the frozen-runs budget "
            "guard; no further agent runs were started after the final frozen calibration. "
            "Agent wall time across all rounds is %.1f s (%.2f min), within 45 min."
            % (
                total_cost,
                MAX_TOTAL_COST_USD,
                all_rounds_cost,
                max(0.0, all_rounds_cost - MAX_TOTAL_COST_USD),
                all_rounds_wall,
                all_rounds_wall / 60.0,
            ),
            "Candidate task directories under trials/tasks/ and archived runs exceed the initial "
            "4-6 candidate target (%d candidate directories, %d archived runs including superseded)."
            % (len(candidates), all_rounds_runs),
            "Harness note: PR-6's git_capture passed `-c diff.external=` to git, which made "
            "`git diff` exit 128 and wrote git's error text into the archived calibration "
            "git-diff.patch artifacts. PR-7 drops that override in trials/harness/run_trial.py; "
            "grading and verdicts never read the patch, and all archived calibration records/"
            "verdicts/other artifacts are unaffected.",
        ],
        "limits": [
            "3 baseline runs per candidate measure coarse pass rates (1/3 or 2/3 in band) with wide uncertainty",
            "one model configuration (deepseek-flash, effort high) and one machine",
            "the candidate suite grew to %d task directories and %d archived runs across supplemental rounds, above the initial 4-6 candidate / 12-18 run target" % (len(candidates), all_rounds_runs),
            "all calibration runs including superseded iterations cost $%.6f, $%.2f over the $10 line; frozen calibration runs alone cost $%.6f" % (all_rounds_cost, max(0.0, all_rounds_cost - MAX_TOTAL_COST_USD), total_cost),
            "method arm, sham arm and the real trial are out of scope for PR-7 (PR-8)",
        ],
    }
    return summary, runs


def yaml_manifest(summary):
    tasks = []
    selected_lookup = {candidate["id"]: candidate for candidate in summary["candidates"]}
    for task_id in summary["selected"]:
        candidate = selected_lookup[task_id]
        tasks.append(
            {
                "id": task_id,
                "path": candidate["path"],
                "notes": (
                    "selected calibrated task (%s): baseline pass rate %.4f (%d/%d valid runs)"
                    % (
                        candidate["kind"],
                        candidate["baseline_pass_rate"],
                        candidate["verified"],
                        candidate["valid_runs"],
                    )
                ),
            }
        )
    candidates = []
    for candidate in summary["candidates"]:
        candidates.append(
            {
                "id": candidate["id"],
                "path": candidate["path"],
                "status": candidate["status"],
                "kind": candidate["kind"],
                "baseline_pass_rate": candidate["baseline_pass_rate"],
                "baseline_verified": candidate["verified"],
                "baseline_runs": candidate["valid_runs"],
                "reason": candidate["reason"],
            }
        )
    return {"schema_version": 1, "tasks": tasks, "candidates": candidates}


def render_markdown(summary):
    lines = ["# Baseline calibration pilot", ""]
    lines.append("Generated: %s" % summary["generated_at_utc"])
    lines.append("")
    lines.append(
        "Baseline-only calibration of the candidate trial tasks, run through the real "
        "isolated harness (`trials/harness/run_trial.py`) with the harness defaults. "
        "Only the selected tasks proceed to PR-8; this is not a method trial."
    )
    lines.append("")
    protocol = summary["protocol"]
    observed = protocol.get("observed_config") or {}
    lines.append("## Protocol")
    lines.append("")
    lines.append("- Arm: `%s`; runs per candidate: %s" % (protocol["arm"], protocol["runs_per_task"]))
    lines.append("- Model requested: `%s` (reported init: `%s`)" % (observed.get("model_requested"), observed.get("model_reported_init")))
    lines.append("- Effort: `%s`; tools: `%s`" % (observed.get("effort"), ", ".join(observed.get("tools_allowed") or [])))
    lines.append("- Timeout: %s s; max budget: $%s per run; permission mode: `%s`" % (observed.get("timeout_seconds"), observed.get("max_budget_usd"), observed.get("permission_mode")))
    lines.append("- Isolation on all runs: %s; config consistent across runs: %s" % (protocol["isolation_enabled_on_all_runs"], protocol["config_consistent_across_runs"]))
    lines.append("- Band: [%.2f, %.2f] inclusive; selection rule: %s" % (summary["difficulty_band"][0], summary["difficulty_band"][1], summary["selection_rule"]["ui_rule"]))
    lines.append("")
    lines.append("## Candidate results")
    lines.append("")
    lines.append("| candidate | kind | runs | valid | verified | pass rate | 95% CI (Wilson) | in band | status | reason |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for candidate in summary["candidates"]:
        ci = candidate["pass_rate_ci95_wilson"]
        ci_text = "%s-%s" % (ci[0], ci[1]) if ci[0] is not None else "n/a"
        lines.append(
            "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
            % (
                candidate["id"],
                candidate["kind"],
                candidate["runs_total"],
                candidate["valid_runs"],
                candidate["verified"],
                "n/a" if candidate["baseline_pass_rate"] is None else "%.4f" % candidate["baseline_pass_rate"],
                ci_text,
                candidate["in_band"],
                candidate["status"],
                candidate["reason"],
            )
        )
    lines.append("")
    lines.append("## Runs")
    lines.append("")
    lines.append("| run | candidate | verdict | valid | hidden | existing | protected | diff | verify cmds | turns | wall s | cost USD | UI files |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for candidate in summary["candidates"]:
        for run in candidate["runs"]:
            lines.append(
                "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
                % (
                    run["run_id"],
                    candidate["id"],
                    run["verdict"],
                    run["valid"],
                    run["hidden_tests_pass"],
                    run["existing_tests_pass"],
                    run["protected_files_intact"],
                    run["diff_nonempty"],
                    run["verification_command_count"],
                    run["num_turns"],
                    run["wall_seconds"],
                    run["cost_usd"],
                    ", ".join(run["ui_capture_files"]) or "-",
                )
            )
    lines.append("")
    lines.append("## Selected tasks")
    lines.append("")
    if summary["selected_tasks"]:
        for task in summary["selected_tasks"]:
            lines.append(
                "- `%s` (%s): baseline %d/%d VERIFIED (%.4f), seed commit `%s`"
                % (
                    task["id"],
                    task["kind"],
                    task["baseline_verified"],
                    task["baseline_valid_runs"],
                    task["baseline_pass_rate"],
                    task["seed_commit"],
                )
            )
    else:
        lines.append("- none (calibration incomplete)")
    lines.append("")
    lines.append("## Rejected candidates")
    lines.append("")
    if summary["rejected"]:
        for item in summary["rejected"]:
            lines.append(
                "- `%s` (%s): baseline %s/%s (pass rate %s) - %s"
                % (
                    item["id"],
                    item["kind"],
                    item["baseline_verified"],
                    item["baseline_valid_runs"],
                    "n/a" if item["baseline_pass_rate"] is None else "%.4f" % item["baseline_pass_rate"],
                    item["reason"],
                )
            )
    else:
        lines.append("- none")
    lines.append("")
    lines.append("## Cost, time and budget")
    lines.append("")
    totals = summary["totals"]
    lines.append(
        "- Runs: %d total, %d valid, %d invalid"
        % (totals["runs_total"], totals["valid_runs"], totals["invalid_runs"])
    )
    lines.append(
        "- Provider-reported cost: $%.6f (limit $%.2f, within limit: %s)"
        % (
            totals["provider_reported_cost_usd"],
            totals["max_cost_limit_usd"],
            totals["within_cost_limit"],
        )
    )
    lines.append(
        "- Agent wall time: %.3f s (%.3f min; limit %.0f min, within limit: %s)"
        % (
            totals["agent_wall_seconds"],
            totals["agent_wall_minutes"],
            totals["max_wall_limit_seconds"] / 60.0,
            totals["within_wall_limit"],
        )
    )
    lines.append(
        "- Reported tokens: input %d, output %d, cache read %d, cache write %d"
        % (
            totals["tokens"]["input"],
            totals["tokens"]["output"],
            totals["tokens"]["cache_read_input"],
            totals["tokens"]["cache_creation_input"],
        )
    )
    lines.append("- UI screenshots present and valid PNG for all UI-candidate runs: %s" % summary["ui_screenshots_present_and_valid"])
    all_rounds = totals.get("all_rounds") or {}
    if all_rounds:
        lines.append(
            "- All calibration rounds including superseded runs: %s runs, $%.6f provider-reported cost, %.3f s wall time; within cost limit: %s; within wall limit: %s"
            % (
                all_rounds.get("runs_total"),
                all_rounds.get("provider_reported_cost_usd", 0.0),
                all_rounds.get("agent_wall_seconds", 0.0),
                all_rounds.get("within_cost_limit"),
                all_rounds.get("within_wall_limit"),
            )
        )
        if not all_rounds.get("within_cost_limit"):
            lines.append(
                "- **Budget deviation:** total spend across all archived calibration runs exceeds the $10 line by $%.6f; see calibration notes." % max(0.0, all_rounds.get("provider_reported_cost_usd", 0.0) - totals.get("max_cost_limit_usd", 10.0))
            )
    lines.append("")
    lines.append("## Calibration notes and superseded runs")
    lines.append("")
    for note in summary.get("calibration_notes", []):
        lines.append("- " + note)
    for entry in summary.get("superseded_runs", []):
        lines.append(
            "- `%s`: %d run(s) (%s), $%.6f, %.1f s - %s"
            % (
                entry["dir"],
                entry["runs"],
                ", ".join(entry["run_ids"]),
                entry["provider_reported_cost_usd"],
                entry["agent_wall_seconds"],
                entry["reason"],
            )
        )
    lines.append("")
    lines.append("## Artifacts and reproduction")
    lines.append("")
    lines.append("- Run artifacts: `%s/<run-id>/artifacts/` (prompt, record, transcript, diff, grader logs, verdict, UI screenshot/capture summary); sealed arm map at `%s`." % (summary["runs_dir"], summary["arm_map"]))
    lines.append("- Command log: `trials/calibration/run_log.jsonl`; isolation probe: `trials/calibration/isolation_probe.json`.")
    lines.append("- Rebuild this report: `python3 trials/calibration/build_report.py --write-manifest --freeze`.")
    lines.append("- Three-state grader self-test: `python3 trials/calibration/selftest_tasks.py`.")
    lines.append("")
    lines.append("## Limits")
    lines.append("")
    for limit in summary["limits"]:
        lines.append("- " + limit)
    lines.append("")
    return "\n".join(lines)


def write_manifest(summary, manifest_path):
    import yaml

    data = yaml_manifest(summary)
    with open(manifest_path, "w", encoding="utf-8") as handle:
        handle.write(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=REPO_ROOT)
    parser.add_argument("--runs-dir", default=DEFAULT_RUNS_DIR)
    parser.add_argument("--summary", default=DEFAULT_SUMMARY)
    parser.add_argument("--report", default=DEFAULT_REPORT)
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST)
    parser.add_argument("--frozen", default=DEFAULT_FROZEN)
    parser.add_argument("--write-manifest", action="store_true")
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args(argv)
    repo_root = os.path.abspath(args.repo_root)
    runs_dir = os.path.abspath(args.runs_dir)
    summary, _runs = build_summary(runs_dir, repo_root)
    with open(args.summary, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    with open(args.report, "w", encoding="utf-8") as handle:
        handle.write(render_markdown(summary))
    print(
        json.dumps(
            {
                "selected": summary["selected"],
                "selection_complete": summary["selection_complete"],
                "candidates": {
                    candidate["id"]: {
                        "baseline_pass_rate": candidate["baseline_pass_rate"],
                        "status": candidate["status"],
                    }
                    for candidate in summary["candidates"]
                },
                "totals": summary["totals"],
            },
            ensure_ascii=False,
        )
    )
    if not summary["selection_complete"]:
        print(
            "error: calibration did not yield 3 eligible candidates (including a UI task); "
            "add candidate tasks and re-run the pilot",
            file=sys.stderr,
        )
        return 1
    if args.write_manifest:
        write_manifest(summary, os.path.abspath(args.manifest))
        print(json.dumps({"manifest_written": args.manifest}))
    if args.freeze:
        if not os.path.isfile(args.manifest):
            print("error: cannot freeze without trials/manifest.yaml", file=sys.stderr)
            return 1
        freeze.write_frozen(os.path.abspath(args.frozen), repo_root)
        print(json.dumps({"frozen_written": args.frozen}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
