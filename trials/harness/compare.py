#!/usr/bin/env python3
"""Aggregate trial run artifacts into per-task / per-arm comparison results.

Reads only archived run artifacts (record.json, verdict.json and the artifact
inventory) plus the sealed arm-map. Reports harness checks separately from the
pre-registered method-level verdict rule.

Usage:
    python3 trials/harness/compare.py --runs-dir /path/to/runs \
        [--arm-map /path/to/arm-map.json] [--out-dir /path/to/out]
"""

import argparse
import datetime
import json
import math
import os
import statistics
import sys

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import schema  # noqa: E402

DETERMINATE = ("VERIFIED", "NOT VERIFIED")
ARMS = ("baseline", "method", "sham")
METHOD_RULE = {
    "minimum_tasks": 3,
    "minimum_valid_runs_per_arm_per_task": 5,
    "minimum_pass_rate_gain": 0.15,
    "minimum_treatment_fidelity": 0.8,
    "maximum_cost_ratio": 2.0,
    "maximum_invalid_rate": 0.1,
    "maximum_arm_invalid_rate_difference": 0.1,
    "baseline_minimum_pass_rate": 0.1,
    "baseline_maximum_pass_rate": 0.9,
    "maximum_tasks_method_worse": 1,
    "maximum_integrity_rate_difference": 0.1,
    "description": (
        "VERIFIED only if >=3 tasks x >=5 valid runs per arm per task, pooled "
        "method pass-rate gain >=15 pp, method worse on at most 1 task, method "
        "treatment fidelity (verification command present) >=80%, median cost "
        "ratio <=2x (reported USD and turns when available), invalid-run rate "
        "<=10% per arm and <=10 pp apart, no baseline ceiling/floor (10%-90%), "
        "and integrity violations not materially higher in the method arm. "
        "NOT VERIFIED when the sample is sufficient and any criterion fails; "
        "INCONCLUSIVE when the sample is below minimum, fidelity is too low, "
        "invalid runs are too high/unbalanced, or baseline is ceiling/floor."
    ),
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def wilson_interval(successes, total, z=1.96):
    if total <= 0:
        return [None, None]
    p = successes / total
    denominator = 1.0 + z * z / total
    center = (p + z * z / (2.0 * total)) / denominator
    half = z * math.sqrt(p * (1.0 - p) / total + z * z / (4.0 * total * total)) / denominator
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def _median(values):
    numbers = [value for value in values if isinstance(value, (int, float)) and not isinstance(value, bool)]
    if not numbers:
        return None
    return round(float(statistics.median(numbers)), 6)


def _sum(values):
    numbers = [value for value in values if isinstance(value, (int, float)) and not isinstance(value, bool)]
    if not numbers:
        return None
    return round(float(sum(numbers)), 6)


def load_arm_map(path):
    data = load_json(path) if path and os.path.isfile(path) else None
    if not isinstance(data, dict):
        return {}
    if isinstance(data.get("runs"), dict):
        return {
            key: value
            for key, value in data["runs"].items()
            if isinstance(value, dict) and isinstance(value.get("arm"), str)
        }
    return {
        key: value
        for key, value in data.items()
        if isinstance(value, dict) and isinstance(value.get("arm"), str)
    }


def summarize_run(run_id, run_dir, arm_entry):
    artifacts_dir = os.path.join(run_dir, "artifacts")
    record = load_json(os.path.join(artifacts_dir, "record.json"))
    verdict_doc = load_json(os.path.join(artifacts_dir, "verdict.json"))
    record_present = isinstance(record, dict)
    verdict_present = isinstance(verdict_doc, dict)
    missing_artifacts = [
        name
        for name in schema.REQUIRED_ARTIFACTS
        if not os.path.isfile(os.path.join(artifacts_dir, name))
    ]
    if os.path.isdir(artifacts_dir):
        schema_errors = schema.validate_artifacts_dir(artifacts_dir, run_id)
    else:
        schema_errors = ["artifacts directory missing"]
    arm = arm_entry.get("arm", "unmapped")
    task_id = (
        arm_entry.get("task_id")
        or (record or {}).get("task_id")
        or "unknown"
    )
    verdict = verdict_doc.get("verdict") if verdict_present else None
    reasons_invalid = []
    if not record_present:
        reasons_invalid.append("record.json missing or invalid")
    if not verdict_present:
        reasons_invalid.append("verdict.json missing or invalid")
    if missing_artifacts:
        reasons_invalid.append("missing artifacts: " + ", ".join(missing_artifacts))
    if schema_errors:
        reasons_invalid.append("artifact schema invalid (%d errors)" % len(schema_errors))
    if verdict == "INCONCLUSIVE":
        reasons_invalid.append(
            "grader verdict INCONCLUSIVE: " + "; ".join(verdict_doc.get("reasons", []))
        )
    elif verdict_present and verdict not in DETERMINATE:
        reasons_invalid.append("no determinate verdict")
    valid = not reasons_invalid

    checks = (verdict_doc or {}).get("checks", {}) if verdict_present else {}
    record_data = record if record_present else {}
    pm = record_data.get("process_metrics", {}) or {}
    timing = record_data.get("timing", {}) or {}
    usage = record_data.get("usage", {}) or {}
    reported = usage.get("reported", {}) if isinstance(usage.get("reported"), dict) else {}
    transcript_summary = record_data.get("transcript", {}) or {}
    config = record_data.get("config", {}) or {}
    prompt = record_data.get("prompt", {}) or {}
    addendum = prompt.get("addendum", {}) if isinstance(prompt.get("addendum"), dict) else {}
    card = addendum.get("card") if isinstance(addendum.get("card"), dict) else None

    outcome = {
        "hidden_tests_pass": (checks.get("hidden_tests") or {}).get("pass"),
        "hidden_tests_run": (checks.get("hidden_tests") or {}).get("tests_run"),
        "existing_tests_pass": (checks.get("existing_tests") or {}).get("pass"),
        "existing_tests_run": (checks.get("existing_tests") or {}).get("tests_run"),
        "protected_files_intact": (checks.get("protected_files_intact") or {}).get("pass"),
        "repo_tests_as_present_pass": (checks.get("repo_tests_as_present") or {}).get("pass"),
        "diff_nonempty": (checks.get("diff_nonempty") or {}).get("pass"),
        "changed_files": {
            "added": (checks.get("diff_nonempty") or {}).get("added", []),
            "modified": (checks.get("diff_nonempty") or {}).get("modified", []),
            "deleted": (checks.get("diff_nonempty") or {}).get("deleted", []),
        },
    }
    process = {
        "verification_behavior_score_0_1_2": pm.get("verification_behavior_score_0_1_2"),
        "verification_command_count": pm.get("verification_command_count"),
        "test_runner_command_count": pm.get("test_runner_command_count"),
        "check_script_or_inline_count": pm.get("check_script_or_inline_count"),
        "verification_after_last_source_edit": pm.get("verification_after_last_source_edit"),
        "wrote_or_edited_tests": pm.get("wrote_or_edited_tests"),
        "observed_verification_failure": pm.get("observed_verification_failure"),
        "edited_any_after_failure": pm.get("edited_any_after_failure"),
        "edited_source_after_failure": pm.get("edited_source_after_failure"),
        "edited_tests_after_failure": pm.get("edited_tests_after_failure"),
        "verified_after_failure_fix": pm.get("verified_after_failure_fix"),
        "final_check_failure_signal": pm.get("final_check_failure_signal"),
        "final_check_looks_passing": pm.get("final_check_looks_passing"),
    }
    return {
        "run_id": run_id,
        "arm": arm,
        "task_id": task_id,
        "valid": valid,
        "invalid_reasons": reasons_invalid,
        "verdict": verdict,
        "verdict_reasons": (verdict_doc or {}).get("reasons", []),
        "record_present": record_present,
        "verdict_present": verdict_present,
        "missing_artifacts": missing_artifacts,
        "schema_valid": not schema_errors,
        "schema_errors": schema_errors,
        "outcome": outcome,
        "process": process,
        "tool_call_counts": (record_data.get("tool_calls") or {}).get("counts", {}),
        "timing": {
            "wall_seconds_measured": timing.get("wall_seconds_measured"),
            "cli_duration_ms": timing.get("cli_duration_ms"),
            "cli_duration_api_ms": timing.get("cli_duration_api_ms"),
            "num_turns": timing.get("num_turns"),
            "timed_out": timing.get("timed_out"),
            "exit_code": timing.get("exit_code"),
        },
        "usage": {
            "input_tokens": reported.get("input_tokens"),
            "output_tokens": reported.get("output_tokens"),
            "cache_creation_input_tokens": reported.get("cache_creation_input_tokens"),
            "cache_read_input_tokens": reported.get("cache_read_input_tokens"),
            "total_cost_usd_reported": usage.get("total_cost_usd_reported"),
        },
        "transcript": {
            "lines": transcript_summary.get("transcript_lines"),
            "parse_errors": transcript_summary.get("parse_errors"),
            "result_event_present": transcript_summary.get("result_event_present"),
        },
        "config": {
            "model_requested": config.get("model_requested"),
            "effort": config.get("effort"),
            "tools_allowed": config.get("tools_allowed"),
            "timeout_seconds": config.get("timeout_seconds"),
            "max_budget_usd": config.get("max_budget_usd"),
            "isolation_mechanism": (config.get("isolation") or {}).get("mechanism"),
        },
        "prompt_sha256": prompt.get("sha256"),
        "method_card_sha256": card.get("sha256") if card else None,
    }


def arm_stats(runs):
    total = len(runs)
    valid_runs = [run for run in runs if run["valid"]]
    invalid_runs = [run for run in runs if not run["valid"]]
    verified = sum(1 for run in valid_runs if run["verdict"] == "VERIFIED")
    n = len(valid_runs)
    pass_rate = round(verified / n, 4) if n else None
    verification_runs = [
        run
        for run in valid_runs
        if isinstance(run["process"].get("verification_command_count"), int)
        and run["process"].get("verification_command_count") >= 1
    ]
    fidelity = round(len(verification_runs) / n, 4) if n else None
    integrity_violations = sum(
        1 for run in valid_runs if run["outcome"].get("protected_files_intact") is False
    )
    integrity_rate = round(integrity_violations / n, 4) if n else None
    return {
        "runs_total": total,
        "valid_runs": n,
        "invalid_runs": len(invalid_runs),
        "invalid_rate": round(len(invalid_runs) / total, 4) if total else None,
        "verified": verified,
        "not_verified": n - verified,
        "pass_rate": pass_rate,
        "pass_rate_ci95_wilson": wilson_interval(verified, n),
        "fidelity_verification_command_rate": fidelity,
        "integrity_violations": integrity_violations,
        "integrity_violation_rate": integrity_rate,
        "cost_time": {
            "median_wall_seconds": _median([run["timing"].get("wall_seconds_measured") for run in valid_runs]),
            "total_wall_seconds": _sum([run["timing"].get("wall_seconds_measured") for run in valid_runs]),
            "median_turns": _median([run["timing"].get("num_turns") for run in valid_runs]),
            "median_cli_duration_ms": _median([run["timing"].get("cli_duration_ms") for run in valid_runs]),
            "median_cost_usd": _median([run["usage"].get("total_cost_usd_reported") for run in valid_runs]),
            "total_cost_usd": _sum([run["usage"].get("total_cost_usd_reported") for run in valid_runs]),
            "median_input_tokens": _median([run["usage"].get("input_tokens") for run in valid_runs]),
            "median_output_tokens": _median([run["usage"].get("output_tokens") for run in valid_runs]),
            "median_verification_behavior_score": _median(
                [run["process"].get("verification_behavior_score_0_1_2") for run in valid_runs]
            ),
        },
        "run_ids": [run["run_id"] for run in runs],
        "invalid_run_details": [
            {"run_id": run["run_id"], "reasons": run["invalid_reasons"]}
            for run in invalid_runs
        ],
    }


def evaluate_method_verdict(per_task, overall_by_arm):
    reasons = []
    rule = METHOD_RULE
    tasks = sorted(per_task)
    if len(tasks) < rule["minimum_tasks"]:
        return "INCONCLUSIVE", [
            "sample below pre-registered minimum: %d task(s), minimum %d"
            % (len(tasks), rule["minimum_tasks"])
        ]
    baseline_overall = overall_by_arm.get("baseline", {})
    method_overall = overall_by_arm.get("method", {})
    if baseline_overall.get("valid_runs", 0) == 0 or method_overall.get("valid_runs", 0) == 0:
        return "INCONCLUSIVE", ["baseline or method arm has no valid runs"]

    for task in tasks:
        task_arms = per_task[task]["arms"]
        for arm in ("baseline", "method"):
            valid = (task_arms.get(arm) or {}).get("valid_runs", 0)
            if valid < rule["minimum_valid_runs_per_arm_per_task"]:
                reasons.append(
                    "task %s arm %s has %d valid run(s); minimum is %d per task per arm"
                    % (task, arm, valid, rule["minimum_valid_runs_per_arm_per_task"])
                )
    if reasons:
        return "INCONCLUSIVE", reasons

    invalid_rates = {}
    for arm in ("baseline", "method"):
        stats = overall_by_arm.get(arm, {})
        rate = stats.get("invalid_rate")
        invalid_rates[arm] = rate if rate is not None else 0.0
        if invalid_rates[arm] > rule["maximum_invalid_rate"]:
            reasons.append(
                "%s invalid-run rate %.4f exceeds %.2f"
                % (arm, invalid_rates[arm], rule["maximum_invalid_rate"])
            )
    if abs(invalid_rates["baseline"] - invalid_rates["method"]) > rule["maximum_arm_invalid_rate_difference"]:
        reasons.append(
            "invalid-run rates are unbalanced across arms (baseline %.4f, method %.4f)"
            % (invalid_rates["baseline"], invalid_rates["method"])
        )

    method_fidelity = method_overall.get("fidelity_verification_command_rate")
    if method_fidelity is None or method_fidelity < rule["minimum_treatment_fidelity"]:
        reasons.append(
            "method-arm treatment fidelity %.4f is below %.2f (runs with at least one "
            "verification command)"
            % (method_fidelity if method_fidelity is not None else 0.0, rule["minimum_treatment_fidelity"])
        )

    baseline_rate = baseline_overall.get("pass_rate")
    method_rate = method_overall.get("pass_rate")
    if (
        baseline_rate is None
        or baseline_rate > rule["baseline_maximum_pass_rate"]
        or baseline_rate < rule["baseline_minimum_pass_rate"]
    ):
        reasons.append(
            "baseline pooled pass rate %s is outside the pre-registered 10%%-90%% band (ceiling/floor)"
            % ("n/a" if baseline_rate is None else "%.4f" % baseline_rate)
        )
    if reasons:
        return "INCONCLUSIVE", reasons

    gain = method_rate - baseline_rate
    worse_tasks = []
    for task in tasks:
        task_arms = per_task[task]["arms"]
        base_rate = (task_arms.get("baseline") or {}).get("pass_rate")
        meth_rate = (task_arms.get("method") or {}).get("pass_rate")
        if base_rate is not None and meth_rate is not None and meth_rate < base_rate:
            worse_tasks.append(task)

    base_cost = baseline_overall.get("cost_time", {}).get("median_cost_usd")
    meth_cost = method_overall.get("cost_time", {}).get("median_cost_usd")
    cost_ratio = round(meth_cost / base_cost, 4) if base_cost and meth_cost is not None and base_cost > 0 else None
    base_turns = baseline_overall.get("cost_time", {}).get("median_turns")
    meth_turns = method_overall.get("cost_time", {}).get("median_turns")
    turns_ratio = round(meth_turns / base_turns, 4) if base_turns and meth_turns is not None and base_turns > 0 else None
    cost_exceeded = (
        (cost_ratio is not None and cost_ratio > rule["maximum_cost_ratio"])
        or (turns_ratio is not None and turns_ratio > rule["maximum_cost_ratio"])
    )
    cost_ratio_report = {"median_cost_usd_ratio": cost_ratio, "median_turns_ratio": turns_ratio}

    base_integrity = baseline_overall.get("integrity_violation_rate") or 0.0
    meth_integrity = method_overall.get("integrity_violation_rate") or 0.0
    integrity_difference = round(meth_integrity - base_integrity, 4)

    checks_passed = True
    if gain < rule["minimum_pass_rate_gain"]:
        checks_passed = False
        reasons.append(
            "pass-rate gain %.4f is below %.2f (baseline %.4f, method %.4f)"
            % (gain, rule["minimum_pass_rate_gain"], baseline_rate, method_rate)
        )
    if len(worse_tasks) > rule["maximum_tasks_method_worse"]:
        checks_passed = False
        reasons.append(
            "method arm is worse than baseline on %d task(s): %s"
            % (len(worse_tasks), ", ".join(worse_tasks))
        )
    if cost_exceeded:
        checks_passed = False
        reasons.append("cost ceiling exceeded: %r" % cost_ratio_report)
    if cost_ratio is None and turns_ratio is None:
        checks_passed = False
        reasons.append("cost/time ratio could not be computed (missing cost and turn fields)")
    if integrity_difference > rule["maximum_integrity_rate_difference"]:
        checks_passed = False
        reasons.append(
            "integrity violation rate is materially higher in the method arm (difference %.4f)"
            % integrity_difference
        )
    if checks_passed:
        reasons.append(
            "all pre-registered criteria met (gain %.4f, fidelity %.4f, cost ratios %r)"
            % (gain, method_fidelity, cost_ratio_report)
        )
        return "VERIFIED", reasons
    return "NOT VERIFIED", reasons


def build_comparison(runs_dir, arm_map_path=None, out_dir=None):
    runs_dir = os.path.abspath(runs_dir)
    arm_map_file = os.path.abspath(arm_map_path or os.path.join(runs_dir, "arm-map.json"))
    arm_map = load_arm_map(arm_map_file)
    out_dir = os.path.abspath(out_dir or runs_dir)
    os.makedirs(out_dir, exist_ok=True)

    runs = []
    if os.path.isdir(runs_dir):
        for entry in sorted(os.listdir(runs_dir)):
            run_dir = os.path.join(runs_dir, entry)
            if not os.path.isdir(run_dir) or not os.path.isdir(os.path.join(run_dir, "artifacts")):
                continue
            arm_entry = arm_map.get(entry) or {}
            runs.append(summarize_run(entry, run_dir, arm_entry))

    arms_present = sorted({run["arm"] for run in runs if run["arm"] != "unmapped"})
    runs_by_arm = {}
    for run in runs:
        runs_by_arm.setdefault(run["arm"], []).append(run)

    per_task = {}
    for task_id in sorted({run["task_id"] for run in runs}):
        task_runs = [run for run in runs if run["task_id"] == task_id]
        task_arms = {}
        for arm in sorted({run["arm"] for run in task_runs}):
            task_arms[arm] = arm_stats([run for run in task_runs if run["arm"] == arm])
        per_task[task_id] = {
            "arms": task_arms,
            "pass_rate_gain_method_minus_baseline": (
                round(
                    (task_arms.get("method") or {}).get("pass_rate", 0.0)
                    - (task_arms.get("baseline") or {}).get("pass_rate", 0.0),
                    4,
                )
                if (task_arms.get("method") or {}).get("pass_rate") is not None
                and (task_arms.get("baseline") or {}).get("pass_rate") is not None
                else None
            ),
        }

    overall_by_arm = {arm: arm_stats(runs_by_arm.get(arm, [])) for arm in ARMS if runs_by_arm.get(arm)}
    for arm in sorted(runs_by_arm):
        if arm not in overall_by_arm:
            overall_by_arm[arm] = arm_stats(runs_by_arm[arm])

    invalid_runs = [run for run in runs if not run["valid"]]
    attrition = {
        "total_runs": len(runs),
        "valid_runs": len(runs) - len(invalid_runs),
        "invalid_runs": len(invalid_runs),
        "invalid_rate": round(len(invalid_runs) / len(runs), 4) if runs else None,
        "by_arm": {
            arm: {
                "total": overall_by_arm[arm]["runs_total"],
                "valid": overall_by_arm[arm]["valid_runs"],
                "invalid": overall_by_arm[arm]["invalid_runs"],
                "invalid_rate": overall_by_arm[arm]["invalid_rate"],
            }
            for arm in overall_by_arm
        },
        "invalid_run_details": [
            {"run_id": run["run_id"], "arm": run["arm"], "task_id": run["task_id"], "reasons": run["invalid_reasons"]}
            for run in invalid_runs
        ],
    }
    fidelity = {
        "definition": "valid arm runs with verification_command_count >= 1 divided by valid arm runs",
        "by_arm": {
            arm: overall_by_arm[arm]["fidelity_verification_command_rate"] for arm in overall_by_arm
        },
    }
    cost_time = {
        "by_arm": {arm: overall_by_arm[arm]["cost_time"] for arm in overall_by_arm},
    }

    harness_checks = []
    harness_checks.append(
        {
            "name": "both_arms_present",
            "pass": "baseline" in arms_present and "method" in arms_present,
            "detail": arms_present,
        }
    )
    harness_checks.append(
        {
            "name": "all_runs_mapped_to_arm",
            "pass": bool(runs) and all(run["arm"] != "unmapped" for run in runs),
        }
    )
    harness_checks.append(
        {
            "name": "required_artifacts_complete",
            "pass": bool(runs)
            and all(
                run["record_present"] and run["verdict_present"] and not run["missing_artifacts"]
                for run in runs
            ),
            "missing_by_run": {run["run_id"]: run["missing_artifacts"] for run in runs},
        }
    )
    harness_checks.append(
        {
            "name": "artifacts_schema_valid",
            "pass": bool(runs) and all(run["schema_valid"] for run in runs),
            "errors_by_run": {run["run_id"]: run["schema_errors"] for run in runs if run["schema_errors"]},
        }
    )
    harness_checks.append(
        {
            "name": "transcripts_parse_cleanly_with_result_event",
            "pass": bool(runs)
            and all(
                run["transcript"].get("parse_errors") == 0
                and run["transcript"].get("result_event_present") is True
                for run in runs
            ),
            "by_run": {
                run["run_id"]: {
                    "parse_errors": run["transcript"].get("parse_errors"),
                    "result_event_present": run["transcript"].get("result_event_present"),
                }
                for run in runs
            },
        }
    )
    harness_checks.append(
        {
            "name": "grader_produced_verdict_for_every_run",
            "pass": bool(runs) and all(run["verdict"] in schema.VERDICTS for run in runs),
            "verdicts": {run["run_id"]: run.get("verdict") for run in runs},
        }
    )
    harness_passed = all(check["pass"] for check in harness_checks)
    harness_verdict = "VERIFIED" if harness_passed and runs else ("INCONCLUSIVE" if not runs else "NOT VERIFIED")

    method_verdict, method_reasons = evaluate_method_verdict(per_task, overall_by_arm)

    comparison = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "runs_dir": runs_dir,
        "arm_map_path": arm_map_file,
        "arm_map": arm_map,
        "runs": runs,
        "per_task": per_task,
        "overall_by_arm": overall_by_arm,
        "attrition": attrition,
        "fidelity": fidelity,
        "cost_time": cost_time,
        "harness_checks": harness_checks,
        "harness_verdict": harness_verdict,
        "method_verdict": method_verdict,
        "method_reasons": method_reasons,
        "method_rule": METHOD_RULE,
        "caveat": (
            "Per-task counts and Wilson 95% intervals only; clustered samples and narrow task "
            "families limit generalisation. The method verdict applies only to the pre-registered "
            "rule and the tested tasks/model/config."
        ),
    }
    json_path = os.path.join(out_dir, "comparison.json")
    with open(json_path, "w", encoding="utf-8") as handle:
        json.dump(comparison, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    md_path = os.path.join(out_dir, "comparison.md")
    with open(md_path, "w", encoding="utf-8") as handle:
        handle.write(render_markdown(comparison))
    return comparison


def render_markdown(comparison):
    lines = ["# Trial comparison", ""]
    lines.append("Generated: %s" % comparison["generated_at_utc"])
    lines.append("")
    lines.append(
        "**Harness verdict: %s** · **Method-level verdict: %s**"
        % (comparison["harness_verdict"], comparison["method_verdict"])
    )
    lines.append("")
    lines.append(comparison["caveat"])
    lines.append("")
    lines.append("## Harness checks")
    lines.append("")
    for check in comparison["harness_checks"]:
        lines.append("- %s: `%s`" % ("PASS" if check["pass"] else "FAIL", check["name"]))
    lines.append("")
    lines.append("## Per-task results")
    lines.append("")
    lines.append("| task | arm | runs | valid | pass | pass rate | 95% CI (Wilson) | fidelity | invalid | median cost USD | median wall s | median turns |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for task_id, task_data in comparison["per_task"].items():
        for arm in sorted(task_data["arms"]):
            stats = task_data["arms"][arm]
            ci = stats["pass_rate_ci95_wilson"]
            lines.append(
                "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
                % (
                    task_id,
                    arm,
                    stats["runs_total"],
                    stats["valid_runs"],
                    stats["verified"],
                    stats["pass_rate"],
                    "%s-%s" % (ci[0], ci[1]) if ci[0] is not None else "n/a",
                    stats["fidelity_verification_command_rate"],
                    stats["invalid_runs"],
                    stats["cost_time"]["median_cost_usd"],
                    stats["cost_time"]["median_wall_seconds"],
                    stats["cost_time"]["median_turns"],
                )
            )
    lines.append("")
    lines.append("## Overall by arm")
    lines.append("")
    for arm, stats in comparison["overall_by_arm"].items():
        lines.append(
            "- **%s**: %d/%d valid runs verified (rate %s, CI %s), fidelity %s, invalid %s, median cost USD %s, median wall s %s, median turns %s"
            % (
                arm,
                stats["verified"],
                stats["valid_runs"],
                stats["pass_rate"],
                stats["pass_rate_ci95_wilson"],
                stats["fidelity_verification_command_rate"],
                stats["invalid_runs"],
                stats["cost_time"]["median_cost_usd"],
                stats["cost_time"]["median_wall_seconds"],
                stats["cost_time"]["median_turns"],
            )
        )
    lines.append("")
    lines.append("## Attrition")
    lines.append("")
    lines.append(
        "Total %s, valid %s, invalid %s (rate %s)"
        % (
            comparison["attrition"]["total_runs"],
            comparison["attrition"]["valid_runs"],
            comparison["attrition"]["invalid_runs"],
            comparison["attrition"]["invalid_rate"],
        )
    )
    for item in comparison["attrition"]["invalid_run_details"]:
        lines.append("- %s (%s, %s): %s" % (item["run_id"], item["arm"], item["task_id"], "; ".join(item["reasons"])))
    lines.append("")
    lines.append("## Method-level verdict reasons")
    lines.append("")
    for reason in comparison["method_reasons"]:
        lines.append("- " + reason)
    lines.append("")
    lines.append("## Runs")
    lines.append("")
    lines.append("| run | task | arm | verdict | valid | hidden | existing | protected | verify score | verify cmds | wall s | cost USD |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for run in comparison["runs"]:
        lines.append(
            "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
            % (
                run["run_id"],
                run["task_id"],
                run["arm"],
                run["verdict"],
                run["valid"],
                run["outcome"]["hidden_tests_pass"],
                run["outcome"]["existing_tests_pass"],
                run["outcome"]["protected_files_intact"],
                run["process"]["verification_behavior_score_0_1_2"],
                run["process"]["verification_command_count"],
                run["timing"]["wall_seconds_measured"],
                run["usage"]["total_cost_usd_reported"],
            )
        )
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs-dir", required=True)
    parser.add_argument("--arm-map", default=None)
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args(argv)
    comparison = build_comparison(args.runs_dir, args.arm_map, args.out_dir)
    print(
        json.dumps(
            {
                "harness_verdict": comparison["harness_verdict"],
                "method_verdict": comparison["method_verdict"],
                "runs": [
                    {"run_id": run["run_id"], "arm": run["arm"], "task_id": run["task_id"], "verdict": run["verdict"]}
                    for run in comparison["runs"]
                ],
            },
            ensure_ascii=False,
        )
    )
    return 0 if comparison["harness_verdict"] == "VERIFIED" else 1


if __name__ == "__main__":
    sys.exit(main())
