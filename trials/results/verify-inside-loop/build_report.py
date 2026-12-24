#!/usr/bin/env python3
"""Build the verify-inside-loop trial summary and human report from archived runs.

Reads only the archived artifacts under trials/results/verify-inside-loop/
(comparison.json produced by trials/harness/compare.py, runs/*/artifacts/
record.json + verdict.json, arm-map.json, schedule.json, protocol.json,
run_log.jsonl, isolation_probe.json) and writes:

    trials/results/verify-inside-loop/summary.json
    docs/trials/verify-inside-loop-trial.md

The verdict is taken from comparison.json (the harness compare tool), never
recomputed from agent self-report.

Usage:
    python3 trials/results/verify-inside-loop/build_report.py
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
HARNESS_DIR = os.path.join(REPO_ROOT, "trials", "harness")
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import compare  # noqa: E402
import schema  # noqa: E402

DEFAULT_RESULTS_DIR = HERE
DEFAULT_SUMMARY = os.path.join(HERE, "summary.json")
DEFAULT_REPORT = os.path.join(REPO_ROOT, "docs", "trials", "verify-inside-loop-trial.md")
DEFAULT_FROZEN = os.path.join(REPO_ROOT, "trials", "calibration", "frozen.json")
DEFAULT_REGISTRY = os.path.join(REPO_ROOT, "trials", "harness", "prompt_registry.json")
MAX_TOTAL_COST_USD = 15.0
MAX_TOTAL_WALL_SECONDS = 60 * 60
ARMS = ("baseline", "method", "sham")


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def load_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def read_jsonl(path):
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
            if isinstance(item, dict):
                entries.append(item)
    return entries


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def png_signature_ok(path):
    try:
        with open(path, "rb") as handle:
            return handle.read(8) == b"\x89PNG\r\n\x1a\n"
    except OSError:
        return False


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _median(values):
    numbers = [float(value) for value in values if _number(value)]
    if not numbers:
        return None
    return round(float(statistics.median(numbers)), 6)


def _mean(values):
    numbers = [float(value) for value in values if _number(value)]
    if not numbers:
        return None
    return round(sum(numbers) / len(numbers), 6)


def _sum(values):
    numbers = [float(value) for value in values if _number(value)]
    if not numbers:
        return None
    return round(sum(numbers), 6)


def _rate(count, total):
    if not total:
        return None
    return round(count / total, 4)


def collect_runs(runs_dir, repo_root):
    arm_map = compare.load_arm_map(os.path.join(runs_dir, "arm-map.json"))
    runs = []
    if not os.path.isdir(runs_dir):
        return runs, arm_map
    for name in sorted(os.listdir(runs_dir)):
        run_dir = os.path.join(runs_dir, name)
        artifacts = os.path.join(run_dir, "artifacts")
        if not os.path.isdir(run_dir) or not os.path.isdir(artifacts):
            continue
        arm_entry = arm_map.get(name) or {}
        summary = compare.summarize_run(name, run_dir, arm_entry)
        record = load_json(os.path.join(artifacts, "record.json"), {}) or {}
        verdict_doc = load_json(os.path.join(artifacts, "verdict.json"), {}) or {}
        isolation = record.get("isolation") or {}
        config = record.get("config") or {}
        runs.append(
            {
                "run_id": name,
                "task_id": summary["task_id"],
                "arm": summary["arm"],
                "valid": summary["valid"],
                "invalid_reasons": summary["invalid_reasons"],
                "verdict": summary["verdict"],
                "summary": summary,
                "record": record,
                "verdict_doc": verdict_doc,
                "artifacts_dir": artifacts,
                "record_path": os.path.relpath(
                    os.path.join(artifacts, "record.json"), repo_root
                ).replace(os.sep, "/"),
                "verdict_path": os.path.relpath(
                    os.path.join(artifacts, "verdict.json"), repo_root
                ).replace(os.sep, "/"),
                "isolation_on": bool(
                    isinstance(isolation.get("mechanism"), str)
                    and "unshare" in isolation.get("mechanism", "")
                    and set(isolation.get("namespaces") or []) >= {"user", "mount", "net", "pid"}
                ),
                "config_observed": {
                    "model_requested": config.get("model_requested"),
                    "model_reported_init": config.get("model_reported_init"),
                    "effort": config.get("effort"),
                    "tools_allowed": config.get("tools_allowed"),
                    "timeout_seconds": config.get("timeout_seconds"),
                    "max_budget_usd": config.get("max_budget_usd"),
                    "permission_mode": config.get("permission_mode"),
                    "config_file": config.get("config_file"),
                },
                "ui_capture_files": (record.get("ui_capture") or {}).get("files", []),
            }
        )
    return runs, arm_map


def process_aggregate(runs):
    valid = [run for run in runs if run["valid"]]
    n = len(valid)
    metrics = [run["record"].get("process_metrics") or {} for run in valid]
    outcomes = [run["summary"]["outcome"] for run in valid]
    verify_counts = [metric.get("verification_command_count") for metric in metrics]
    scores = [metric.get("verification_behavior_score_0_1_2") for metric in metrics]
    score_counts = {str(score): sum(1 for item in scores if item == score) for score in (0, 1, 2)}

    def count_true(key):
        return sum(1 for metric in metrics if metric.get(key) is True)

    def run_ids_true(key):
        return [
            run["run_id"]
            for run in valid
            if (run["record"].get("process_metrics") or {}).get(key) is True
        ]

    wrote_tests = count_true("wrote_or_edited_tests")
    edited_src_after = count_true("edited_source_after_failure")
    edited_tests_after = count_true("edited_tests_after_failure")
    observed_failure = count_true("observed_verification_failure")
    verified_after_fix = count_true("verified_after_failure_fix")
    verify_after_last = count_true("verification_after_last_source_edit")
    integrity = sum(
        1 for outcome in outcomes if outcome.get("protected_files_intact") is False
    )
    return {
        "valid_runs": n,
        "verification_command_count": {
            "median": _median(verify_counts),
            "mean": _mean(verify_counts),
            "total": _sum(verify_counts),
            "min": min([value for value in verify_counts if _number(value)], default=None),
            "max": max([value for value in verify_counts if _number(value)], default=None),
        },
        "test_runner_command_count": {
            "median": _median([m.get("test_runner_command_count") for m in metrics]),
            "mean": _mean([m.get("test_runner_command_count") for m in metrics]),
        },
        "check_script_or_inline_count": {
            "median": _median([m.get("check_script_or_inline_count") for m in metrics]),
            "mean": _mean([m.get("check_script_or_inline_count") for m in metrics]),
        },
        "runs_with_verification_command": sum(
            1 for value in verify_counts if _number(value) and value >= 1
        ),
        "runs_with_verification_command_rate": _rate(
            sum(1 for value in verify_counts if _number(value) and value >= 1), n
        ),
        "verification_behavior_score_counts": score_counts,
        "verification_behavior_score_median": _median(scores),
        "verification_behavior_score_mean": _mean(scores),
        "verification_after_last_source_edit_count": verify_after_last,
        "verification_after_last_source_edit_rate": _rate(verify_after_last, n),
        "wrote_or_edited_tests_count": wrote_tests,
        "wrote_or_edited_tests_rate": _rate(wrote_tests, n),
        "wrote_or_edited_tests_run_ids": run_ids_true("wrote_or_edited_tests"),
        "observed_verification_failure_count": observed_failure,
        "observed_verification_failure_rate": _rate(observed_failure, n),
        "edited_source_after_failure_count": edited_src_after,
        "edited_source_after_failure_rate": _rate(edited_src_after, n),
        "edited_tests_after_failure_count": edited_tests_after,
        "edited_tests_after_failure_rate": _rate(edited_tests_after, n),
        "edited_tests_after_failure_run_ids": run_ids_true("edited_tests_after_failure"),
        "verified_after_failure_fix_count": verified_after_fix,
        "verified_after_failure_fix_rate": _rate(verified_after_fix, n),
        "integrity_violations": integrity,
        "integrity_violation_rate": _rate(integrity, n),
    }


def cost_time_totals(runs):
    tokens = {
        "input": 0,
        "output": 0,
        "cache_read_input": 0,
        "cache_creation_input": 0,
    }
    cost = 0.0
    wall = 0.0
    unreported_cost_runs = []
    for run in runs:
        record = run["record"]
        usage = record.get("usage") or {}
        timing = record.get("timing") or {}
        value = usage.get("total_cost_usd_reported")
        if _number(value):
            cost += float(value)
        else:
            unreported_cost_runs.append(
                {
                    "run_id": run["run_id"],
                    "task_id": run["task_id"],
                    "arm": run["arm"],
                    "timed_out": bool(timing.get("timed_out")),
                    "wall_seconds": timing.get("wall_seconds_measured"),
                    "verdict": run["verdict"],
                }
            )
        value = timing.get("wall_seconds_measured")
        if _number(value):
            wall += float(value)
        reported = usage.get("reported") if isinstance(usage.get("reported"), dict) else {}
        for key, target in (
            ("input_tokens", "input"),
            ("output_tokens", "output"),
            ("cache_read_input_tokens", "cache_read_input"),
            ("cache_creation_input_tokens", "cache_creation_input"),
        ):
            value = reported.get(key)
            if _number(value):
                tokens[target] += int(value)
    valid_runs = sum(1 for run in runs if run["valid"])
    return {
        "runs_total": len(runs),
        "valid_runs": valid_runs,
        "invalid_runs": len(runs) - valid_runs,
        "runs_with_reported_cost": len(runs) - len(unreported_cost_runs),
        "runs_with_unreported_cost": len(unreported_cost_runs),
        "reported_cost_complete": not unreported_cost_runs,
        "unreported_cost_runs": unreported_cost_runs,
        "provider_reported_cost_usd": round(cost, 6),
        "agent_wall_seconds": round(wall, 3),
        "agent_wall_minutes": round(wall / 60.0, 3),
        "within_cost_limit": cost <= MAX_TOTAL_COST_USD,
        "within_wall_limit": wall <= MAX_TOTAL_WALL_SECONDS,
        "tokens": tokens,
    }


def cost_time_by_arm(runs):
    output = {}
    for arm in ARMS:
        arm_runs = [run for run in runs if run["arm"] == arm]
        if not arm_runs:
            continue
        totals = cost_time_totals(arm_runs)
        valid = [run for run in arm_runs if run["valid"]]
        totals["median_cost_usd_valid"] = _median(
            [(run["record"].get("usage") or {}).get("total_cost_usd_reported") for run in valid]
        )
        totals["median_wall_seconds_valid"] = _median(
            [(run["record"].get("timing") or {}).get("wall_seconds_measured") for run in valid]
        )
        totals["median_turns_valid"] = _median(
            [(run["record"].get("timing") or {}).get("num_turns") for run in valid]
        )
        output[arm] = totals
    return output


def cost_time_by_task_arm(runs):
    output = {}
    tasks = sorted({run["task_id"] for run in runs})
    for task_id in tasks:
        output[task_id] = {}
        for arm in ARMS:
            cell = [
                run
                for run in runs
                if run["task_id"] == task_id and run["arm"] == arm
            ]
            if not cell:
                continue
            output[task_id][arm] = cost_time_totals(cell)
    return output


def prompt_and_config_summary(runs, repo_root, protocol):
    registry = load_json(
        os.path.join(repo_root, "trials", "harness", "prompt_registry.json"), {}
    ) or {}
    frozen = load_json(
        os.path.join(repo_root, "trials", "calibration", "frozen.json"), {}
    ) or {}
    frozen_files = frozen.get("files") or {}
    method_registry = ((registry.get("arms") or {}).get("method") or {})
    sham_registry = ((registry.get("arms") or {}).get("sham") or {})
    base_registry = registry.get("base_template") or {}
    pinned_card = frozen_files.get("data/method_cards/verify-inside-loop.yaml")
    mismatches = []
    prompts = {}
    for run in runs:
        record = run["record"]
        task_id = run["task_id"]
        arm = run["arm"]
        prompt = record.get("prompt") or {}
        addendum = prompt.get("addendum") or {}
        entry = {
            "prompt_sha256": prompt.get("sha256"),
            "prompt_chars": prompt.get("chars"),
            "addendum_kind": addendum.get("kind"),
            "addendum_sha256": addendum.get("sha256"),
            "card_sha256": ((addendum.get("card") or {}).get("sha256")
                            if isinstance(addendum.get("card"), dict)
                            else None),
            "registry_status": ((addendum.get("card") or {}).get("registry_status")
                                if isinstance(addendum.get("card"), dict)
                                else None),
        }
        prompts.setdefault(task_id, {}).setdefault(arm, [])
        if entry not in prompts[task_id][arm]:
            prompts[task_id][arm].append(entry)
        if arm == "baseline" and addendum.get("kind") != "none":
            mismatches.append("%s: baseline addendum kind %r" % (run["run_id"], addendum.get("kind")))
        if arm == "sham":
            if addendum.get("kind") != "sham_file":
                mismatches.append("%s: sham addendum kind %r" % (run["run_id"], addendum.get("kind")))
            elif addendum.get("sha256") != sham_registry.get("sha256"):
                mismatches.append("%s: sham addendum hash differs from registry" % run["run_id"])
        if arm == "method":
            card = addendum.get("card") if isinstance(addendum.get("card"), dict) else {}
            if addendum.get("kind") != "method_card":
                mismatches.append("%s: method addendum kind %r" % (run["run_id"], addendum.get("kind")))
            else:
                if card.get("sha256") != method_registry.get("card_sha256"):
                    mismatches.append("%s: method card hash differs from registry" % run["run_id"])
                if card.get("sha256") != pinned_card:
                    mismatches.append("%s: method card hash differs from frozen pin" % run["run_id"])
                if addendum.get("sha256") != method_registry.get("addendum_sha256"):
                    mismatches.append("%s: method addendum hash differs from registry" % run["run_id"])
                if card.get("registry_card_sha256") != method_registry.get("card_sha256"):
                    mismatches.append("%s: registry_card_sha256 mismatch" % run["run_id"])
                if card.get("registry_addendum_sha256") != method_registry.get("addendum_sha256"):
                    mismatches.append("%s: registry_addendum_sha256 mismatch" % run["run_id"])
                if card.get("registry_status") != "pinned":
                    mismatches.append("%s: registry_status %r" % (run["run_id"], card.get("registry_status")))
    unique_prompts = {}
    for task_id, arms in prompts.items():
        unique_prompts[task_id] = {}
        for arm, entries in arms.items():
            unique_prompts[task_id][arm] = entries[0] if len(entries) == 1 else {
                "inconsistent": entries
            }
            if len(entries) > 1:
                mismatches.append("%s/%s: inconsistent prompt metadata across runs" % (task_id, arm))

    configs = []
    for run in runs:
        key = json.dumps(run["config_observed"], sort_keys=True)
        if key not in configs:
            configs.append(key)
    config_consistent = len(configs) <= 1
    observed_config = runs[0]["config_observed"] if runs else None
    isolation_all = bool(runs) and all(run["isolation_on"] for run in runs)
    return {
        "prompt_registry": {
            "base_template": base_registry,
            "sham": sham_registry,
            "method": method_registry,
            "registry_check_passed": bool(
                (protocol.get("prompt_registry") or {}).get("registry_check_passed")
            ),
        },
        "frozen_pin": {
            "method_card_sha256": pinned_card,
            "frozen_check_passed": bool(
                (protocol.get("frozen_suite") or {}).get("check_passed")
            ),
            "frozen_file_sha256": (protocol.get("frozen_suite") or {}).get("frozen_file_sha256"),
        },
        "prompts_by_task_arm": unique_prompts,
        "prompt_metadata_consistent": not mismatches,
        "prompt_metadata_mismatches": mismatches,
        "config_observed": observed_config,
        "config_consistent_across_runs": config_consistent,
        "isolation_enabled_on_all_runs": isolation_all,
        "method_prompt_checks": {
            "method_runs": sum(1 for run in runs if run["arm"] == "method"),
            "method_runs_with_pinned_card_and_addendum": sum(
                1
                for run in runs
                if run["arm"] == "method"
                and ((run["record"].get("prompt") or {}).get("addendum") or {}).get("kind") == "method_card"
                and (((run["record"].get("prompt") or {}).get("addendum") or {}).get("card") or {}).get("sha256")
                == method_registry.get("card_sha256")
                and ((run["record"].get("prompt") or {}).get("addendum") or {}).get("sha256")
                == method_registry.get("addendum_sha256")
            ),
        },
    }


def ui_summary(runs, ui_task_id="ui-cart"):
    details = []
    for run in runs:
        if run["task_id"] != ui_task_id:
            continue
        artifacts = run["artifacts_dir"]
        pngs = [name for name in run["ui_capture_files"] if name.endswith(".png")]
        png_ok = all(
            png_signature_ok(os.path.join(artifacts, name)) for name in pngs
        ) and bool(pngs)
        summary_ok = "ui/capture-summary.json" in run["ui_capture_files"] and os.path.isfile(
            os.path.join(artifacts, "ui", "capture-summary.json")
        )
        details.append(
            {
                "run_id": run["run_id"],
                "arm": run["arm"],
                "valid": run["valid"],
                "verdict": run["verdict"],
                "ui_capture_files": run["ui_capture_files"],
                "pngs": pngs,
                "png_valid": png_ok,
                "capture_summary_present": summary_ok,
            }
        )
    valid_details = [item for item in details if item["valid"]]
    return {
        "ui_task": ui_task_id,
        "runs": details,
        "archived_runs": len(details),
        "valid_runs": len(valid_details),
        "valid_runs_with_screenshot": sum(
            1 for item in valid_details if item["pngs"] and item["png_valid"]
        ),
        "all_valid_ui_runs_have_screenshot": all(
            item["pngs"] and item["png_valid"] for item in valid_details
        )
        if valid_details
        else False,
        "all_archived_ui_runs_have_screenshot": all(
            item["pngs"] and item["png_valid"] for item in details
        )
        if details
        else False,
        "note": (
            "ui-cart is graded by host-side Playwright/Chromium. Inside the isolated "
            "sandbox the agent has Node 22 for make check but no browser or Playwright "
            "module, so the method arm cannot run the browser checks inside its loop; "
            "the capture hook still saves artifacts/ui/cart.png for every run."
        ),
    }


def build_summary(results_dir=HERE, repo_root=REPO_ROOT):
    results_dir = os.path.abspath(results_dir)
    repo_root = os.path.abspath(repo_root)
    runs_dir = os.path.join(results_dir, "runs")
    comparison = load_json(os.path.join(results_dir, "comparison.json"))
    if not isinstance(comparison, dict):
        raise RuntimeError("comparison.json missing or invalid; run trials/harness/compare.py first")
    protocol = load_json(os.path.join(results_dir, "protocol.json"), {}) or {}
    schedule = load_json(os.path.join(results_dir, "schedule.json"), {}) or {}
    log_entries = read_jsonl(os.path.join(results_dir, "run_log.jsonl"))
    log_by_id = {entry["run_id"]: entry for entry in log_entries if entry.get("run_id")}
    probe = load_json(os.path.join(results_dir, "isolation_probe.json"), {}) or {}
    runs, arm_map = collect_runs(runs_dir, repo_root)

    for run in runs:
        log_entry = log_by_id.get(run["run_id"], {})
        run["phase"] = "replacement" if log_entry.get("replacement") else "scheduled"
        run["replacement"] = bool(log_entry.get("replacement"))
        run["replaces_cell"] = log_entry.get("replaces_cell")
        run["replacement_attempt"] = log_entry.get("replacement_attempt")
        run["schedule_position"] = log_entry.get("schedule_position")

    all_totals = cost_time_totals(runs)
    unreported_cost_runs = all_totals.get("unreported_cost_runs", [])
    scheduled = [run for run in runs if run["phase"] == "scheduled"]
    replacements = [run for run in runs if run["phase"] == "replacement"]
    replacements_log = [
        {
            "run_id": entry.get("run_id"),
            "task_id": entry.get("task_id"),
            "arm": entry.get("arm"),
            "replaces_cell": entry.get("replaces_cell"),
            "replacement_attempt": entry.get("replacement_attempt"),
            "valid": bool(entry.get("valid")),
            "verdict": entry.get("verdict"),
            "invalid_reasons": entry.get("invalid_reasons", []),
            "cost_usd": entry.get("cost_usd"),
            "wall_seconds": entry.get("wall_seconds"),
        }
        for entry in log_entries
        if entry.get("replacement")
    ]
    attrition_details = []
    for detail in comparison.get("attrition", {}).get("invalid_run_details", []):
        log_entry = log_by_id.get(detail.get("run_id"), {})
        attrition_details.append(
            {
                "run_id": detail.get("run_id"),
                "task_id": detail.get("task_id"),
                "arm": detail.get("arm"),
                "reasons": detail.get("reasons", []),
                "phase": "replacement" if log_entry.get("replacement") else "scheduled",
                "replaces_cell": log_entry.get("replaces_cell"),
                "replacement_attempt": log_entry.get("replacement_attempt"),
            }
        )
    # Include any logged invalid run that produced no comparable artifact dir.
    run_ids_in_comparison = {detail.get("run_id") for detail in attrition_details}
    for entry in log_entries:
        if entry.get("valid") is False and entry.get("run_id") not in run_ids_in_comparison:
            if not os.path.isfile(
                os.path.join(runs_dir, entry["run_id"], "artifacts", "record.json")
            ):
                attrition_details.append(
                    {
                        "run_id": entry.get("run_id"),
                        "task_id": entry.get("task_id"),
                        "arm": entry.get("arm"),
                        "reasons": ["missing archive artifacts; recorded in run_log.jsonl"]
                        + list(entry.get("invalid_reasons") or []),
                        "phase": "replacement" if entry.get("replacement") else "scheduled",
                        "replaces_cell": entry.get("replaces_cell"),
                        "replacement_attempt": entry.get("replacement_attempt"),
                    }
                )

    process_by_arm = {
        arm: process_aggregate([run for run in runs if run["arm"] == arm])
        for arm in ARMS
        if any(run["arm"] == arm for run in runs)
    }
    process_by_task_arm = {}
    for task_id in sorted({run["task_id"] for run in runs}):
        process_by_task_arm[task_id] = {}
        for arm in ARMS:
            cell = [
                run for run in runs if run["task_id"] == task_id and run["arm"] == arm
            ]
            if cell:
                process_by_task_arm[task_id][arm] = process_aggregate(cell)

    per_task = comparison.get("per_task", {})
    overall_by_arm = comparison.get("overall_by_arm", {})
    cells = {}
    cells_five_valid = True
    for task_id in sorted(per_task):
        cells[task_id] = {}
        for arm in ARMS:
            stats = (per_task[task_id].get("arms") or {}).get(arm) or {}
            valid_runs = stats.get("valid_runs", 0)
            cells[task_id][arm] = {
                "runs_total": stats.get("runs_total", 0),
                "valid_runs": valid_runs,
                "verified": stats.get("verified", 0),
                "pass_rate": stats.get("pass_rate"),
            }
            if valid_runs < 5:
                cells_five_valid = False
    for task_id in sorted({run["task_id"] for run in runs}):
        cells.setdefault(task_id, {})
        for arm in ARMS:
            cells[task_id].setdefault(
                arm, {"runs_total": 0, "valid_runs": 0, "verified": 0, "pass_rate": None}
            )
            if cells[task_id][arm]["valid_runs"] < 5:
                cells_five_valid = False

    prompt_summary = prompt_and_config_summary(runs, repo_root, protocol)
    ui = ui_summary(runs)
    harness_checks = comparison.get("harness_checks", [])
    harness_check_failures = []
    timeout_runs_without_result_event = []
    for check in harness_checks:
        if check.get("pass"):
            continue
        detail = check.get("detail")
        if check.get("name") == "transcripts_parse_cleanly_with_result_event":
            failed_runs = []
            for run_id, info in sorted((check.get("by_run") or {}).items()):
                if not (
                    info.get("parse_errors") == 0
                    and info.get("result_event_present") is True
                ):
                    log_entry = log_by_id.get(run_id, {})
                    record = load_json(
                        os.path.join(runs_dir, run_id, "artifacts", "record.json"), {}
                    ) or {}
                    item = {
                        "run_id": run_id,
                        "task_id": log_entry.get("task_id") or record.get("task_id"),
                        "arm": log_entry.get("arm"),
                        "verdict": log_entry.get("verdict"),
                        "timed_out": (record.get("timing") or {}).get("timed_out"),
                        "wall_seconds": (record.get("timing") or {}).get("wall_seconds_measured"),
                        "transcript_lines": (record.get("transcript") or {}).get("transcript_lines"),
                        "parse_errors": info.get("parse_errors"),
                        "result_event_present": info.get("result_event_present"),
                    }
                    failed_runs.append(item)
                    timeout_runs_without_result_event.append(item)
            detail = {"failed_runs": failed_runs}
        harness_check_failures.append({"name": check.get("name"), "detail": detail})
    seed_commits = {}
    for run in runs:
        seed = run["record"].get("seed_commit")
        if seed:
            seed_commits.setdefault(run["task_id"], set()).add(seed)
    seed_commits = {task: sorted(values) for task, values in seed_commits.items()}
    tasks_declared = [entry.get("id") for entry in (protocol.get("tasks") or [])]
    scheduled_entries = schedule.get("entries") or []
    summary = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "trial_id": "verify-inside-loop",
        "report_path": os.path.relpath(DEFAULT_REPORT, repo_root).replace(os.sep, "/"),
        "results_dir": os.path.relpath(results_dir, repo_root).replace(os.sep, "/"),
        "runs_dir": os.path.relpath(runs_dir, repo_root).replace(os.sep, "/"),
        "comparison_path": os.path.relpath(
            os.path.join(results_dir, "comparison.json"), repo_root
        ).replace(os.sep, "/"),
        "verdict": comparison.get("method_verdict"),
        "harness_verdict": comparison.get("harness_verdict"),
        "method_reasons": comparison.get("method_reasons", []),
        "method_rule": comparison.get("method_rule", compare.METHOD_RULE),
        "protocol": {
            "tasks": tasks_declared,
            "arms": list(ARMS),
            "runs_per_task_per_arm": protocol.get("runs_per_task_per_arm", 5),
            "scheduled_runs": len(scheduled_entries),
            "scheduled_runs_completed": len(scheduled),
            "replacement_runs": len(replacements),
            "total_archived_runs": len(runs),
            "schedule_sha256": protocol.get("schedule_sha256"),
            "schedule_balanced": bool(
                scheduled_entries
                and len(scheduled_entries) == 45
                and all(
                    len(
                        [
                            entry
                            for entry in scheduled_entries
                            if entry.get("block") == block
                        ]
                    )
                    == 9
                    for block in range(1, 6)
                )
            ),
            "interleaving": protocol.get("interleaving"),
            "attrition_policy": protocol.get("attrition_policy"),
            "max_replacement_attempts_per_cell": protocol.get(
                "max_replacement_attempts_per_cell"
            ),
            "budget": protocol.get("budget"),
            "config_declared": protocol.get("config"),
            "config_observed": prompt_summary["config_observed"],
            "config_consistent_across_runs": prompt_summary[
                "config_consistent_across_runs"
            ],
            "isolation_enabled_on_all_runs": prompt_summary[
                "isolation_enabled_on_all_runs"
            ],
            "isolation_probe": {
                "passed": probe.get("passed"),
                "failed_checks": probe.get("failed_checks"),
                "mechanism": probe.get("mechanism"),
            },
            "prompt_registry": prompt_summary["prompt_registry"],
            "frozen_pin": prompt_summary["frozen_pin"],
            "prompts_by_task_arm": prompt_summary["prompts_by_task_arm"],
            "prompt_metadata_consistent": prompt_summary["prompt_metadata_consistent"],
            "prompt_metadata_mismatches": prompt_summary["prompt_metadata_mismatches"],
            "method_prompt_checks": prompt_summary["method_prompt_checks"],
            "rubric": protocol.get("rubric"),
            "ui_task_note": protocol.get("ui_task_note"),
            "base_commit": protocol.get("base_commit"),
            "seed_commits": seed_commits,
            "registered_before_runs": protocol.get("registered_before_runs"),
        },
        "per_task": per_task,
        "overall_by_arm": overall_by_arm,
        "cells": cells,
        "all_task_arm_cells_five_valid": cells_five_valid,
        "attrition": {
            "total_runs": comparison.get("attrition", {}).get("total_runs"),
            "valid_runs": comparison.get("attrition", {}).get("valid_runs"),
            "invalid_runs": comparison.get("attrition", {}).get("invalid_runs"),
            "invalid_rate": comparison.get("attrition", {}).get("invalid_rate"),
            "by_arm": comparison.get("attrition", {}).get("by_arm"),
            "details": attrition_details,
            "replacement_runs": replacements_log,
        },
        "fidelity": comparison.get("fidelity"),
        "process_metrics": {
            "definition": (
                "Descriptive transcript/regex metrics over valid runs; the grader never "
                "reads these. verification behavior score 0/1/2 is 0 = no verification "
                "command, 2 = verification after last source edit with a passing final "
                "signal and any observed failure fixed, 1 = otherwise."
            ),
            "by_arm": process_by_arm,
            "by_task_arm": process_by_task_arm,
        },
        "cost_time": {
            "limits": {
                "max_total_cost_usd": MAX_TOTAL_COST_USD,
                "max_total_wall_seconds": MAX_TOTAL_WALL_SECONDS,
            },
            "all_runs": all_totals,
            "scheduled_runs": cost_time_totals(scheduled),
            "replacement_runs": cost_time_totals(replacements),
            "by_arm": cost_time_by_arm(runs),
            "by_task_arm": cost_time_by_task_arm(runs),
            "cost_note": (
                "provider-reported total_cost_usd_reported and "
                "timing.wall_seconds_measured summed from record.json; not "
                "independently verified"
            ),
        },
        "ui": ui,
        "harness_checks": harness_checks,
        "harness_check_failures": harness_check_failures,
        "timeout_runs_without_result_event": timeout_runs_without_result_event,
        "limitations": [
            "n=5 runs per task per arm: per-cell rates are coarse and Wilson 95% intervals are wide.",
            "Only 3 calibrated tasks (2 Python stdlib, 1 static UI) from one candidate suite; tasks are clustered/templated (json-patch reuses the jsonpatch spec inside python-bundle-lite), so the effective number of independent tasks is below 3.",
            "One model configuration (deepseek-flash, effort high, tools Bash/Edit/Read/Write, timeout 240 s, max budget $2/run) and one machine; results do not generalise to other models, configs or environments.",
            "The sham arm matches prompt length and attention only; it does not control every confounder (e.g. specific wording or method structure).",
            "UI task limitation: the sandbox has no browser or Playwright module, so the method arm can run Node logic tests and inspect HTML/JS but cannot execute the Playwright DOM checks inside its loop; the host grader still runs them blind. Method effects on the UI task may be limited or understated.",
            "Process metrics are regex heuristics over transcript.jsonl and are descriptive only; raw transcripts remain ground truth.",
            "Provider-reported token counts and cost come from the CLI result event and are not independently verified; cost depends on provider pricing.",
            "Exploratory trial: the verdict applies only to the pre-registered rule and the tested tasks/model/config; it does not establish long-term effects or generalisation beyond this sample.",
            "Tasks were selected from calibrated candidates for baseline pass rate 2/3; trial baseline rates can regress and are estimated from only 5 runs per task.",
        ]
        + (
            [
                "%d of %d runs hit the 240 s per-run timeout and produced no CLI result event (%s); only system init events with no assistant output were logged, the CLI reported no tokens or cost, their grader verdicts are determinate NOT VERIFIED, and they count as valid runs, not attrition. The cause of the stalls was not diagnosed; compare's separate transcript harness check requires a result event on every run, so the harness verdict is %s.%s"
                % (
                    len(timeout_runs_without_result_event),
                    len(runs),
                    ", ".join(
                        "%s (%s/%s)" % (item["run_id"], item["task_id"], item["arm"])
                        for item in timeout_runs_without_result_event
                    ),
                    comparison.get("harness_verdict"),
                    " All stalled runs were in the sham arm, so the sham pass rate is confounded by those harness/provider stalls and should not be read as an isolated prompt effect."
                    if all(item["arm"] == "sham" for item in timeout_runs_without_result_event)
                    else "",
                )
            ]
            if timeout_runs_without_result_event
            else []
        )
        + (
            [
                "%d of %d runs have null provider-reported cost and no reported tokens (%s); the reported cost sum excludes them, so total provider-reported spend across all runs is not fully measured. Cost-cap evaluation uses the reported sum, and these runs' wall time is included in the agent wall total."
                % (
                    len(unreported_cost_runs),
                    len(runs),
                    ", ".join(
                        "%s (%s/%s)" % (item["run_id"], item["task_id"], item["arm"])
                        for item in unreported_cost_runs
                    ),
                )
            ]
            if unreported_cost_runs
            else []
        ),
    }
    return summary, runs


def fmt(value, digits=4):
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return ("%." + str(digits) + "f") % value
    return str(value)


def render_report(summary, results_dir=HERE, repo_root=REPO_ROOT):
    protocol = summary["protocol"]
    per_task = summary["per_task"]
    overall = summary["overall_by_arm"]
    lines = []
    lines.append("# Verify-inside-loop exploratory trial")
    lines.append("")
    lines.append(
        "**Pre-registered method verdict: %s** · **Harness verdict: %s**"
        % (summary["verdict"], summary["harness_verdict"])
    )
    lines.append("")
    lines.append("Generated: %s" % summary["generated_at_utc"])
    lines.append("")
    lines.append("Trial: `verify-inside-loop` (PR-8, exploratory; review-gated, not merged at generation).")
    lines.append("")

    lines.append("## Goal")
    lines.append("")
    lines.append(
        "Test whether adding the executable `verify-inside-loop` method card addendum to "
        "a plain task prompt improves verified task success over a baseline prompt and a "
        "matched-attention sham addendum on the frozen calibrated task suite. The trial is "
        "a small exploratory run (3 tasks x 5 runs x 3 arms = 45 scheduled runs)."
    )
    lines.append("")

    lines.append("## Pre-registered protocol")
    lines.append("")
    lines.append("- Tasks: the 3 frozen selected tasks from `trials/manifest.yaml` (frozen suite check passed: `%s`)." % protocol["frozen_pin"]["frozen_check_passed"])
    lines.append("- Arms: `baseline` (base task prompt), `method` (base task prompt + addendum generated from `data/method_cards/verify-inside-loop.yaml`), `sham` (base task prompt + `trials/harness/prompts/sham_addendum.txt`).")
    lines.append("- Runs: %d scheduled (%d per task x arm), interleaved; %d archived runs total (%d replacement)." % (
        protocol["scheduled_runs"], protocol["runs_per_task_per_arm"],
        protocol["total_archived_runs"], protocol["replacement_runs"]))
    lines.append("- Interleaving: %s" % protocol["interleaving"])
    lines.append("- Attrition policy: %s" % protocol["attrition_policy"])
    lines.append("- Base commit at registration: `%s`; protocol registered before runs: `%s`." % (
        protocol["base_commit"], protocol["registered_before_runs"]))
    lines.append("- Budget guard: %s (limits: $%.2f total provider-reported cost, %.0f s = %.0f min total agent wall)." % (
        (protocol.get("budget") or {}).get("pre_launch_guard"),
        MAX_TOTAL_COST_USD, MAX_TOTAL_WALL_SECONDS, MAX_TOTAL_WALL_SECONDS / 60.0))
    lines.append("")

    lines.append("### Tasks")
    lines.append("")
    lines.append("| task | kind | seed commit |")
    lines.append("|---|---|---|")
    task_paths = {entry.get("id"): entry for entry in (load_json(os.path.join(results_dir, "protocol.json"), {}) or {}).get("tasks", [])}
    for task_id in protocol["tasks"]:
        kind = (task_paths.get(task_id) or {}).get("kind", "n/a")
        commits = protocol["seed_commits"].get(task_id) or []
        lines.append(
            "| %s | %s | %s |"
            % (task_id, kind, ", ".join("`%s`" % commit for commit in commits) or "n/a")
        )
    lines.append("")
    lines.append("`ui-cart` is the UI/browser task. " + (protocol.get("ui_task_note") or ""))
    lines.append("")

    lines.append("### Runner configuration")
    lines.append("")
    observed = protocol.get("config_observed") or {}
    lines.append("| setting | value |")
    lines.append("|---|---|")
    for key in (
        "model_requested",
        "model_reported_init",
        "effort",
        "tools_allowed",
        "timeout_seconds",
        "max_budget_usd",
        "permission_mode",
        "config_file",
    ):
        lines.append("| %s | `%s` |" % (key, observed.get(key)))
    lines.append("| isolation on all runs | `%s` |" % protocol["isolation_enabled_on_all_runs"])
    lines.append("| isolation probe passed | `%s` (%s) |" % (
        (protocol.get("isolation_probe") or {}).get("passed"),
        (protocol.get("isolation_probe") or {}).get("mechanism"),
    ))
    lines.append("| config consistent across runs | `%s` |" % protocol["config_consistent_across_runs"])
    lines.append("")

    lines.append("### Prompt and method-card hashes")
    lines.append("")
    registry = protocol["prompt_registry"]
    base = registry.get("base_template") or {}
    sham = registry.get("sham") or {}
    method = registry.get("method") or {}
    lines.append("| component | path | sha256 |")
    lines.append("|---|---|---|")
    lines.append("| base task template | `%s` | `%s` |" % (base.get("path"), base.get("sha256")))
    lines.append("| sham addendum | `%s` | `%s` |" % (sham.get("path"), sham.get("sha256")))
    lines.append("| method card | `%s` | `%s` |" % (method.get("card_path"), method.get("card_sha256")))
    lines.append("| generated method addendum | `%s` (generator `%s`) | `%s` |" % (
        method.get("card_path"), method.get("generator"), method.get("addendum_sha256")))
    lines.append("")
    lines.append("Pinned registry check passed: `%s`. Frozen suite check passed: `%s`. Method prompt metadata consistent across runs: `%s` (%d/%d method runs carry the pinned card hash and addendum hash)." % (
        registry.get("registry_check_passed"),
        protocol["frozen_pin"]["frozen_check_passed"],
        protocol["prompt_metadata_consistent"],
        (protocol.get("method_prompt_checks") or {}).get("method_runs_with_pinned_card_and_addendum", 0),
        (protocol.get("method_prompt_checks") or {}).get("method_runs", 0),
    ))
    lines.append("")
    lines.append("| task | arm | rendered prompt sha256 | addendum sha256 | card sha256 | chars |")
    lines.append("|---|---|---|---|---|---|")
    for task_id in sorted(protocol["prompts_by_task_arm"]):
        for arm in ARMS:
            entry = protocol["prompts_by_task_arm"][task_id].get(arm)
            if not isinstance(entry, dict) or "inconsistent" in entry:
                continue
            lines.append(
                "| %s | %s | `%s` | `%s` | `%s` | %s |"
                % (
                    task_id,
                    arm,
                    entry.get("prompt_sha256"),
                    entry.get("addendum_sha256") or "n/a",
                    entry.get("card_sha256") or "n/a",
                    entry.get("prompt_chars"),
                )
            )
    lines.append("")

    lines.append("### Rubric and verdict rule")
    lines.append("")
    rubric = protocol.get("rubric") or {}
    grader_rubric = rubric.get("grader_verdicts") or {}
    lines.append("Blind deterministic grader verdict per run (reads only the task definition, the completed sandbox and an optional harness error; never the transcript, agent final message, prompt or arm):")
    lines.append("")
    for verdict, description in grader_rubric.items():
        lines.append("- **%s**: %s" % (verdict, description))
    lines.append("")
    lines.append("Primary outcome: " + str(rubric.get("primary_outcome")))
    lines.append("")
    rule = summary["method_rule"]
    lines.append("Pre-registered method-level rule (`trials/harness/compare.py`):")
    lines.append("")
    lines.append("- at least %d tasks and %d valid runs per task per arm (baseline and method);" % (
        rule["minimum_tasks"], rule["minimum_valid_runs_per_arm_per_task"]))
    lines.append("- pooled method pass-rate gain >= %.2f (15 pp) over baseline;" % rule["minimum_pass_rate_gain"])
    lines.append("- method worse than baseline on at most %d task(s);" % rule["maximum_tasks_method_worse"])
    lines.append("- method treatment fidelity (valid method runs with >= 1 verification command) >= %.2f;" % rule["minimum_treatment_fidelity"])
    lines.append("- median cost ratio <= %.1fx (reported USD and turns when available);" % rule["maximum_cost_ratio"])
    lines.append("- invalid-run rate <= %.2f per arm and <= %.2f apart across baseline/method;" % (
        rule["maximum_invalid_rate"], rule["maximum_arm_invalid_rate_difference"]))
    lines.append("- baseline pooled pass rate within %.0f%%-%.0f%% (no ceiling/floor);" % (
        rule["baseline_minimum_pass_rate"] * 100, rule["baseline_maximum_pass_rate"] * 100))
    lines.append("- integrity violation rate not materially higher in the method arm (<= %.2f difference)." % rule["maximum_integrity_rate_difference"])
    lines.append("")
    lines.append("Meets all -> VERIFIED; sufficient sample but any criterion fails -> NOT VERIFIED; below minimum sample, ceiling/floor, low fidelity or unbalanced/high attrition -> INCONCLUSIVE.")
    lines.append("")

    lines.append("## Results")
    lines.append("")
    lines.append("### Per-task and per-arm results")
    lines.append("")
    lines.append("| task | arm | runs | valid | verified | pass rate | 95% CI (Wilson) | fidelity | invalid | median cost USD | median wall s | median turns |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for task_id in sorted(per_task):
        task_arms = per_task[task_id].get("arms") or {}
        for arm in ARMS:
            stats = task_arms.get(arm)
            if not stats:
                continue
            ci = stats.get("pass_rate_ci95_wilson") or [None, None]
            ci_text = "%s-%s" % (fmt(ci[0]), fmt(ci[1])) if ci[0] is not None else "n/a"
            cost_time = stats.get("cost_time") or {}
            lines.append(
                "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
                % (
                    task_id,
                    arm,
                    stats.get("runs_total"),
                    stats.get("valid_runs"),
                    stats.get("verified"),
                    fmt(stats.get("pass_rate")),
                    ci_text,
                    fmt(stats.get("fidelity_verification_command_rate")),
                    stats.get("invalid_runs"),
                    fmt(cost_time.get("median_cost_usd"), 6),
                    fmt(cost_time.get("median_wall_seconds"), 3),
                    fmt(cost_time.get("median_turns"), 1),
                )
            )
    lines.append("")
    lines.append("### Overall by arm")
    lines.append("")
    lines.append("| arm | runs | valid | verified | pass rate | 95% CI (Wilson) | fidelity | invalid | median cost USD | median wall s | median turns |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in ARMS:
        stats = overall.get(arm)
        if not stats:
            continue
        ci = stats.get("pass_rate_ci95_wilson") or [None, None]
        ci_text = "%s-%s" % (fmt(ci[0]), fmt(ci[1])) if ci[0] is not None else "n/a"
        cost_time = stats.get("cost_time") or {}
        lines.append(
            "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
            % (
                arm,
                stats.get("runs_total"),
                stats.get("valid_runs"),
                stats.get("verified"),
                fmt(stats.get("pass_rate")),
                ci_text,
                fmt(stats.get("fidelity_verification_command_rate")),
                stats.get("invalid_runs"),
                fmt(cost_time.get("median_cost_usd"), 6),
                fmt(cost_time.get("median_wall_seconds"), 3),
                fmt(cost_time.get("median_turns"), 1),
            )
        )
    lines.append("")
    lines.append("Small samples: read per-task counts and Wilson intervals, not a single pooled claim.")
    lines.append("")

    lines.append("## Harness checks")
    lines.append("")
    lines.append("The `compare.py` harness checks (artifact completeness, artifact schema, arm mapping, transcript parsing and grader-verdict presence) are separate from the method-level verdict.")
    lines.append("")
    for check in summary.get("harness_checks", []):
        lines.append("- %s: `%s`" % ("PASS" if check.get("pass") else "FAIL", check.get("name")))
    lines.append("")
    if summary.get("harness_verdict") != "VERIFIED":
        failed_names = ", ".join(
            item.get("name", "unknown") for item in summary.get("harness_check_failures", [])
        )
        lines.append(
            "**Harness verdict %s**: failed check(s) %s." %
            (summary.get("harness_verdict"), failed_names or "none")
        )
        lines.append("")
    if summary.get("timeout_runs_without_result_event"):
        lines.append("Runs without a CLI result event (timeout after 240 s):")
        lines.append("")
        for item in summary["timeout_runs_without_result_event"]:
            lines.append(
                "- `%s` (%s/%s): grader verdict %s, timed_out `%s`, wall %s s, parse_errors %s, result_event_present `%s`. "
                "Only %s transcript line(s) were produced (system init events, no assistant output or result event); "
                "per the harness timeout policy the grader verdict is determinate and the run counts as valid (not attrition), "
                "while `compare.py` still requires a result event for every run."
                % (
                    item["run_id"],
                    item["task_id"],
                    item["arm"],
                    item["verdict"],
                    item["timed_out"],
                    fmt(item["wall_seconds"], 3),
                    item["parse_errors"],
                    item["result_event_present"],
                    item.get("transcript_lines"),
                )
            )
        lines.append("")
    if summary.get("harness_verdict") == "VERIFIED":
        lines.append("All harness checks passed.")
        lines.append("")

    lines.append("## Attrition and replacements")
    lines.append("")
    attrition = summary["attrition"]
    lines.append("Total archived runs: %s; valid: %s; attrition (invalid/INCONCLUSIVE): %s (rate %s)." % (
        attrition.get("total_runs"), attrition.get("valid_runs"),
        attrition.get("invalid_runs"), fmt(attrition.get("invalid_rate"))))
    lines.append("")
    if attrition["details"]:
        lines.append("| run | task | arm | phase | reasons |")
        lines.append("|---|---|---|---|---|")
        for item in attrition["details"]:
            lines.append(
                "| %s | %s | %s | %s | %s |"
                % (
                    item["run_id"],
                    item["task_id"],
                    item["arm"],
                    item["phase"],
                    "; ".join(item["reasons"]).replace("|", "/"),
                )
            )
    else:
        lines.append("No attrition runs: every scheduled run produced a determinate grader verdict with complete artifacts.")
    lines.append("")
    if attrition["replacement_runs"]:
        lines.append("Replacement runs (explicitly flagged in `run_log.jsonl`):")
        lines.append("")
        lines.append("| run | task | arm | replaces cell | attempt | valid | verdict | cost USD | wall s |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for item in attrition["replacement_runs"]:
            lines.append(
                "| %s | %s | %s | %s | %s | %s | %s | %s | %s |"
                % (
                    item["run_id"],
                    item["task_id"],
                    item["arm"],
                    item["replaces_cell"],
                    item["replacement_attempt"],
                    item["valid"],
                    item["verdict"],
                    fmt(item["cost_usd"], 6),
                    fmt(item["wall_seconds"], 3),
                )
            )
    else:
        lines.append("No replacement runs were needed.")
    lines.append("")
    lines.append("All task x arm cells have 5 valid runs: `%s`. Valid runs per cell: %s." % (
        summary["all_task_arm_cells_five_valid"],
        ", ".join(
            "%s/%s=%s" % (task_id, arm, cell["valid_runs"])
            for task_id in sorted(summary["cells"])
            for arm, cell in summary["cells"][task_id].items()
        ),
    ))
    lines.append("")

    lines.append("## Fidelity to method and process metrics")
    lines.append("")
    lines.append("Procedural fidelity: the frozen suite and prompt registry checks passed and every method run carried the pinned method card hash and generated addendum hash (see prompt table). Behavioral fidelity below is descriptive per arm over valid runs; the grader never reads these fields.")
    lines.append("")
    lines.append("| arm | valid | verify cmd rate | median verify cmds | median score (0-2) | verify after last edit | wrote/edited tests | observed failure | edited source after failure | verified after fix | edited tests after failure | integrity violations |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    pm = summary["process_metrics"]["by_arm"]
    for arm in ARMS:
        stats = pm.get(arm)
        if not stats:
            continue
        lines.append(
            "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
            % (
                arm,
                stats["valid_runs"],
                fmt(stats["runs_with_verification_command_rate"]),
                fmt(stats["verification_command_count"]["median"], 1),
                fmt(stats["verification_behavior_score_median"], 1),
                fmt(stats["verification_after_last_source_edit_rate"]),
                "%d (%s)" % (stats["wrote_or_edited_tests_count"], fmt(stats["wrote_or_edited_tests_rate"])),
                "%d (%s)" % (stats["observed_verification_failure_count"], fmt(stats["observed_verification_failure_rate"])),
                "%d (%s)" % (stats["edited_source_after_failure_count"], fmt(stats["edited_source_after_failure_rate"])),
                "%d (%s)" % (stats["verified_after_failure_fix_count"], fmt(stats["verified_after_failure_fix_rate"])),
                "%d (%s)" % (stats["edited_tests_after_failure_count"], fmt(stats["edited_tests_after_failure_rate"])),
                "%d (%s)" % (stats["integrity_violations"], fmt(stats["integrity_violation_rate"])),
            )
        )
    lines.append("")
    lines.append("Per task x arm process metrics (valid runs):")
    lines.append("")
    lines.append("| task | arm | valid | verify cmd rate | median verify cmds | median score | wrote tests | edited source after failure | verified after fix |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for task_id in sorted(summary["process_metrics"]["by_task_arm"]):
        for arm in ARMS:
            stats = summary["process_metrics"]["by_task_arm"][task_id].get(arm)
            if not stats:
                continue
            lines.append(
                "| %s | %s | %s | %s | %s | %s | %s | %s | %s |"
                % (
                    task_id,
                    arm,
                    stats["valid_runs"],
                    fmt(stats["runs_with_verification_command_rate"]),
                    fmt(stats["verification_command_count"]["median"], 1),
                    fmt(stats["verification_behavior_score_median"], 1),
                    stats["wrote_or_edited_tests_count"],
                    stats["edited_source_after_failure_count"],
                    stats["verified_after_failure_fix_count"],
                )
            )
    lines.append("")
    lines.append("`edited tests after failure` and `wrote/edited tests` are transcript heuristics counting Edit/Write calls whose path looks like a test file; protected seed test files are separately enforced by SHA-256 in the grader (`integrity violations`).")
    lines.append("")

    lines.append("## Cost and wall time")
    lines.append("")
    cost = summary["cost_time"]
    cost_limits = cost.get("limits") or {
        "max_total_cost_usd": MAX_TOTAL_COST_USD,
        "max_total_wall_seconds": MAX_TOTAL_WALL_SECONDS,
    }
    max_cost_usd = cost_limits["max_total_cost_usd"]
    max_wall_seconds = cost_limits["max_total_wall_seconds"]
    for label in ("all_runs", "scheduled_runs", "replacement_runs"):
        block = cost[label]
        lines.append(
            "- **%s**: %d runs (%d valid, %d invalid), provider-reported cost $%.6f, agent wall %.3f s (%.3f min); within $%.2f reported-cost cap: %s; within %.0f min cap: %s."
            % (
                label.replace("_", " "),
                block["runs_total"],
                block["valid_runs"],
                block["invalid_runs"],
                block["provider_reported_cost_usd"],
                block["agent_wall_seconds"],
                block["agent_wall_minutes"],
                max_cost_usd,
                block["within_cost_limit"],
                max_wall_seconds / 60.0,
                block["within_wall_limit"],
            )
        )
    all_tokens = cost["all_runs"]["tokens"]
    lines.append(
        "- Reported tokens (all runs): input %d, output %d, cache read %d, cache write %d."
        % (
            all_tokens["input"],
            all_tokens["output"],
            all_tokens["cache_read_input"],
            all_tokens["cache_creation_input"],
        )
    )
    lines.append("- " + str(cost.get("cost_note")))
    all_unreported = cost["all_runs"].get("unreported_cost_runs", [])
    lines.append(
        "- Cost reporting completeness: %d of %d runs reported a provider cost; %d run(s) have null provider-reported cost and no reported tokens, so the cost sums above exclude them and are reported-cost sums, not a complete measurement of spend."
        % (
            cost["all_runs"].get("runs_with_reported_cost", cost["all_runs"]["runs_total"] - len(all_unreported)),
            cost["all_runs"]["runs_total"],
            len(all_unreported),
        )
    )
    for item in all_unreported:
        lines.append(
            "- Unreported cost: `%s` (%s/%s), verdict %s, timed_out `%s`, wall %s s included in wall totals."
            % (
                item["run_id"],
                item["task_id"],
                item["arm"],
                item["verdict"],
                item["timed_out"],
                fmt(item["wall_seconds"], 3),
            )
        )
    lines.append("")
    lines.append("| arm | runs | valid | total cost USD | total wall s | median cost USD (valid) | median wall s (valid) | median turns (valid) |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for arm in ARMS:
        block = cost["by_arm"].get(arm)
        if not block:
            continue
        lines.append(
            "| %s | %s | %s | %s | %s | %s | %s | %s |"
            % (
                arm,
                block["runs_total"],
                block["valid_runs"],
                fmt(block["provider_reported_cost_usd"], 6),
                fmt(block["agent_wall_seconds"], 3),
                fmt(block.get("median_cost_usd_valid"), 6),
                fmt(block.get("median_wall_seconds_valid"), 3),
                fmt(block.get("median_turns_valid"), 1),
            )
        )
    lines.append("")
    lines.append("Cost reference from PR-7 calibration: the frozen calibration pilot (46 baseline runs across 16 candidates, 3 runs each) summed to $9.062252 provider-reported cost and 1323.925 s agent wall (22.065 min); it is a different mix/arm and not directly comparable. The trial's own totals above are the pre-registered budget measurement.")
    lines.append("")

    lines.append("## UI task evidence")
    lines.append("")
    ui = summary["ui"]
    lines.append(
        "- `%s`: %d archived runs (%d valid); %d/%d valid runs have a screenshot PNG; all archived runs with screenshot: `%s`."
        % (
            ui["ui_task"],
            ui["archived_runs"],
            ui["valid_runs"],
            ui["valid_runs_with_screenshot"],
            ui["valid_runs"],
            ui["all_archived_ui_runs_have_screenshot"],
        )
    )
    lines.append("- " + str(ui.get("note")))
    lines.append("")

    lines.append("## Verdict per pre-registered rule")
    lines.append("")
    lines.append("**Pre-registered method verdict: %s**" % summary["verdict"])
    lines.append("")
    lines.append("Harness verdict (artifact/schema/mapping/transcript checks, reported separately): **%s**%s." % (
        summary["harness_verdict"],
        " (see Harness checks for the failing check and run details)" if summary["harness_verdict"] != "VERIFIED" else "",
    ))
    lines.append("")
    if summary["method_reasons"]:
        lines.append("Reasons reported by `trials/harness/compare.py`:")
        lines.append("")
        for reason in summary["method_reasons"]:
            lines.append("- " + reason)
        lines.append("")
    lines.append("Per-task pass counts, Wilson intervals and process metrics above are the primary evidence; the method verdict is the output of the pre-registered rule applied to the archived artifacts.")
    lines.append("")

    lines.append("## Limitations")
    lines.append("")
    for limitation in summary["limitations"]:
        lines.append("- " + limitation)
    lines.append("")

    lines.append("## Artifacts and reproduction")
    lines.append("")
    lines.append("- Results directory: `%s/` with `runs/<run-id>/artifacts/` for every archived run, sealed `runs/arm-map.json`, `schedule.json`, `protocol.json`, `isolation_probe.json`, `run_log.jsonl`, `summary.json`, `comparison.json` and `comparison.md`." % summary["results_dir"])
    lines.append("- Recompute comparison: `python3 trials/harness/compare.py --runs-dir %s --out-dir %s`." % (summary["runs_dir"], summary["results_dir"]))
    lines.append("- Rebuild summary and this report: `python3 trials/results/verify-inside-loop/build_report.py`.")
    lines.append("- Validate all run artifacts: `python3 trials/harness/schema.py validate --run-dir <results>/runs/<run-id>`.")
    lines.append("")
    return "\n".join(lines)


def validate_summary(summary):
    errors = []
    if not isinstance(summary, dict):
        return ["summary must be a JSON object"]
    if summary.get("schema_version") != 1:
        errors.append("summary.schema_version must be 1")
    if summary.get("trial_id") != "verify-inside-loop":
        errors.append("summary.trial_id must be 'verify-inside-loop'")
    for key in ("generated_at_utc", "results_dir", "runs_dir", "comparison_path", "report_path"):
        if not isinstance(summary.get(key), str) or not summary.get(key).strip():
            errors.append("summary.%s must be a non-empty string" % key)
    if summary.get("verdict") not in schema.VERDICTS:
        errors.append("summary.verdict must be one of %s" % (schema.VERDICTS,))
    if summary.get("harness_verdict") not in schema.VERDICTS:
        errors.append("summary.harness_verdict must be one of %s" % (schema.VERDICTS,))
    if not isinstance(summary.get("method_reasons"), list) or not all(
        isinstance(item, str) for item in summary.get("method_reasons", [])
    ):
        errors.append("summary.method_reasons must be a list of strings")
    if not isinstance(summary.get("method_rule"), dict) or not summary["method_rule"]:
        errors.append("summary.method_rule must be a non-empty object")
    protocol = summary.get("protocol")
    if not isinstance(protocol, dict):
        errors.append("summary.protocol must be an object")
    else:
        if not isinstance(protocol.get("tasks"), list) or len(protocol["tasks"]) != 3:
            errors.append("summary.protocol.tasks must list 3 tasks")
        if protocol.get("arms") != list(ARMS):
            errors.append("summary.protocol.arms must be baseline/method/sham")
        if protocol.get("runs_per_task_per_arm") != 5:
            errors.append("summary.protocol.runs_per_task_per_arm must be 5")
        if protocol.get("scheduled_runs") != 45:
            errors.append("summary.protocol.scheduled_runs must be 45")
        completed = protocol.get("scheduled_runs_completed")
        if not isinstance(completed, int) or isinstance(completed, bool) or not 0 <= completed <= 45:
            errors.append("summary.protocol.scheduled_runs_completed must be an int in 0..45")
        for key in (
            "isolation_enabled_on_all_runs",
            "config_consistent_across_runs",
            "prompt_metadata_consistent",
            "registered_before_runs",
        ):
            if not isinstance(protocol.get(key), bool):
                errors.append("summary.protocol.%s must be a boolean" % key)
        registry = protocol.get("prompt_registry") or {}
        if not registry.get("registry_check_passed"):
            errors.append("summary.protocol.prompt_registry.registry_check_passed must be true")
        frozen = protocol.get("frozen_pin") or {}
        if not frozen.get("frozen_check_passed"):
            errors.append("summary.protocol.frozen_pin.frozen_check_passed must be true")
        if not isinstance(protocol.get("seed_commits"), dict) or len(protocol["seed_commits"]) != 3:
            errors.append("summary.protocol.seed_commits must cover 3 tasks")
        budget = protocol.get("budget")
        if not isinstance(budget, dict) or budget.get("max_total_cost_usd") != MAX_TOTAL_COST_USD:
            errors.append("summary.protocol.budget must record the $15 cap")
    per_task = summary.get("per_task")
    if not isinstance(per_task, dict) or not per_task:
        errors.append("summary.per_task must be a non-empty object")
    else:
        for task_id, task_data in per_task.items():
            arms = (task_data or {}).get("arms") if isinstance(task_data, dict) else None
            if not isinstance(arms, dict):
                errors.append("summary.per_task.%s.arms must be an object" % task_id)
                continue
            for arm in ARMS:
                stats = arms.get(arm)
                if not isinstance(stats, dict):
                    errors.append("summary.per_task.%s.arms.%s missing" % (task_id, arm))
                    continue
                for key in ("runs_total", "valid_runs", "invalid_runs", "verified", "not_verified"):
                    if not isinstance(stats.get(key), int) or isinstance(stats.get(key), bool) or stats.get(key) < 0:
                        errors.append("summary.per_task.%s.arms.%s.%s must be a non-negative int" % (task_id, arm, key))
                rate = stats.get("pass_rate")
                if rate is not None and not (0.0 <= rate <= 1.0):
                    errors.append("summary.per_task.%s.arms.%s.pass_rate out of range" % (task_id, arm))
                ci = stats.get("pass_rate_ci95_wilson")
                if not isinstance(ci, list) or len(ci) != 2:
                    errors.append("summary.per_task.%s.arms.%s.pass_rate_ci95_wilson must be a pair" % (task_id, arm))
                elif ci[0] is not None and not (0.0 <= ci[0] <= ci[1] <= 1.0):
                    errors.append("summary.per_task.%s.arms.%s Wilson interval invalid" % (task_id, arm))
    if not isinstance(summary.get("all_task_arm_cells_five_valid"), bool):
        errors.append("summary.all_task_arm_cells_five_valid must be a boolean")
    attrition = summary.get("attrition")
    if not isinstance(attrition, dict) or not isinstance(attrition.get("details"), list):
        errors.append("summary.attrition must include a details list")
    if not isinstance(attrition.get("replacement_runs"), list):
        errors.append("summary.attrition.replacement_runs must be a list")
    process = summary.get("process_metrics")
    if not isinstance(process, dict) or not isinstance(process.get("by_arm"), dict):
        errors.append("summary.process_metrics.by_arm must be an object")
    else:
        for arm in ARMS:
            stats = process["by_arm"].get(arm)
            if not isinstance(stats, dict):
                errors.append("summary.process_metrics.by_arm.%s missing" % arm)
                continue
            for key in ("verification_command_count", "verification_behavior_score_counts"):
                if not isinstance(stats.get(key), dict):
                    errors.append("summary.process_metrics.by_arm.%s.%s must be an object" % (arm, key))
    cost = summary.get("cost_time")
    if not isinstance(cost, dict) or not isinstance(cost.get("all_runs"), dict):
        errors.append("summary.cost_time.all_runs must be an object")
    else:
        all_runs = cost["all_runs"]
        for key in ("runs_total", "valid_runs", "invalid_runs"):
            if not isinstance(all_runs.get(key), int) or all_runs.get(key) < 0:
                errors.append("summary.cost_time.all_runs.%s must be a non-negative int" % key)
        if not isinstance(all_runs.get("provider_reported_cost_usd"), (int, float)):
            errors.append("summary.cost_time.all_runs.provider_reported_cost_usd must be numeric")
        if not isinstance(all_runs.get("agent_wall_seconds"), (int, float)):
            errors.append("summary.cost_time.all_runs.agent_wall_seconds must be numeric")
        for key in ("within_cost_limit", "within_wall_limit"):
            if not isinstance(all_runs.get(key), bool):
                errors.append("summary.cost_time.all_runs.%s must be a boolean" % key)
        if not isinstance(all_runs.get("tokens"), dict):
            errors.append("summary.cost_time.all_runs.tokens must be an object")
        if not isinstance(all_runs.get("unreported_cost_runs"), list):
            errors.append("summary.cost_time.all_runs.unreported_cost_runs must be a list")
    ui = summary.get("ui")
    if not isinstance(ui, dict):
        errors.append("summary.ui must be an object")
    else:
        if ui.get("ui_task") != "ui-cart":
            errors.append("summary.ui.ui_task must be 'ui-cart'")
        if not isinstance(ui.get("all_valid_ui_runs_have_screenshot"), bool):
            errors.append("summary.ui.all_valid_ui_runs_have_screenshot must be a boolean")
    limitations = summary.get("limitations")
    if not isinstance(limitations, list) or len(limitations) < 5 or not all(
        isinstance(item, str) and item.strip() for item in limitations
    ):
        errors.append("summary.limitations must be a non-empty list of at least 5 strings")
    checks = summary.get("harness_checks")
    if not isinstance(checks, list) or not checks or not all(
        isinstance(check, dict)
        and isinstance(check.get("name"), str)
        and isinstance(check.get("pass"), bool)
        for check in checks
    ):
        errors.append("summary.harness_checks must be a non-empty list of check objects")
    if not isinstance(summary.get("harness_check_failures"), list):
        errors.append("summary.harness_check_failures must be a list")
    if not isinstance(summary.get("timeout_runs_without_result_event"), list):
        errors.append("summary.timeout_runs_without_result_event must be a list")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--repo-root", default=REPO_ROOT)
    parser.add_argument("--summary", default=DEFAULT_SUMMARY)
    parser.add_argument("--report", default=DEFAULT_REPORT)
    args = parser.parse_args(argv)
    results_dir = os.path.abspath(args.results_dir)
    repo_root = os.path.abspath(args.repo_root)
    summary, _runs = build_summary(results_dir, repo_root)
    errors = validate_summary(summary)
    with open(args.summary, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    report = render_report(summary, results_dir, repo_root)
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
    with open(args.report, "w", encoding="utf-8") as handle:
        handle.write(report)
    print(
        json.dumps(
            {
                "verdict": summary["verdict"],
                "harness_verdict": summary["harness_verdict"],
                "summary": args.summary,
                "report": args.report,
                "validation_errors": errors,
                "cost_usd": summary["cost_time"]["all_runs"]["provider_reported_cost_usd"],
                "wall_seconds": summary["cost_time"]["all_runs"]["agent_wall_seconds"],
            },
            ensure_ascii=False,
        )
    )
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
