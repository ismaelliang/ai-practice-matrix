import copy
import datetime
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HARNESS_DIR = REPO_ROOT / "trials" / "harness"
CALIBRATION_DIR = REPO_ROOT / "trials" / "calibration"
RESULTS_DIR = REPO_ROOT / "trials" / "results" / "verify-inside-loop"
RUNS_DIR = RESULTS_DIR / "runs"
REPORT_PATH = REPO_ROOT / "docs" / "trials" / "verify-inside-loop-trial.md"
SUMMARY_PATH = RESULTS_DIR / "summary.json"
PROTOCOL_PATH = RESULTS_DIR / "protocol.json"
SCHEDULE_PATH = RESULTS_DIR / "schedule.json"
LOG_PATH = RESULTS_DIR / "run_log.jsonl"
ARM_MAP_PATH = RUNS_DIR / "arm-map.json"
COMPARISON_PATH = RESULTS_DIR / "comparison.json"
FROZEN_PATH = CALIBRATION_DIR / "frozen.json"
REGISTRY_PATH = HARNESS_DIR / "prompt_registry.json"
MANIFEST_PATH = REPO_ROOT / "trials" / "manifest.yaml"
for path in (HARNESS_DIR, CALIBRATION_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


def _load_local_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, str(RESULTS_DIR / filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Load under unique module names: trials/calibration/build_report.py shares the
# name build_report and is imported by tests/test_trial_tasks.py.
build_report = _load_local_module("trial_results_build_report", "build_report.py")
run_suite = _load_local_module("trial_results_run_suite", "run_suite.py")

import compare  # noqa: E402
import freeze  # noqa: E402
import grade  # noqa: E402
import manifest as manifest_module  # noqa: E402
import prompt_registry  # noqa: E402
import schema  # noqa: E402

ARMS = ("baseline", "method", "sham")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_jsonl(path):
    entries = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            entries.append(json.loads(line))
    return entries


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def task_ids():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as handle:
        import yaml

        data = yaml.safe_load(handle)
    return [task["id"] for task in data["tasks"]]


def archived_runs():
    comparison = load_json(COMPARISON_PATH)
    return comparison["runs"]


def run_artifacts(run_id):
    return RUNS_DIR / run_id / "artifacts"


def log_entries():
    return read_jsonl(LOG_PATH)


def test_result_summary_schema_validation():
    summary = load_json(SUMMARY_PATH)
    assert build_report.validate_summary(summary) == []
    assert summary["verdict"] in schema.VERDICTS
    assert summary["harness_verdict"] in schema.VERDICTS
    assert summary["protocol"]["tasks"] == task_ids()
    assert summary["protocol"]["arms"] == list(ARMS)
    assert summary["protocol"]["scheduled_runs"] == 45
    assert summary["protocol"]["scheduled_runs_completed"] == 45
    assert summary["protocol"]["runs_per_task_per_arm"] == 5
    assert summary["protocol"]["isolation_enabled_on_all_runs"] is True
    assert summary["protocol"]["config_consistent_across_runs"] is True
    assert summary["protocol"]["prompt_metadata_consistent"] is True
    assert summary["protocol"]["registered_before_runs"] is True
    assert summary["all_task_arm_cells_five_valid"] is True
    assert summary["cost_time"]["all_runs"]["within_cost_limit"] is True
    assert summary["cost_time"]["all_runs"]["within_wall_limit"] is True
    assert summary["ui"]["all_valid_ui_runs_have_screenshot"] is True
    assert summary["limitations"]

    bad = copy.deepcopy(summary)
    bad["verdict"] = "MAYBE"
    assert any("verdict" in error for error in build_report.validate_summary(bad))
    bad = copy.deepcopy(summary)
    bad["schema_version"] = 2
    assert any("schema_version" in error for error in build_report.validate_summary(bad))
    bad = copy.deepcopy(summary)
    bad["per_task"]["json-patch"]["arms"]["baseline"]["pass_rate"] = 1.5
    assert any("pass_rate" in error for error in build_report.validate_summary(bad))
    bad = copy.deepcopy(summary)
    bad["limitations"] = []
    assert any("limitations" in error for error in build_report.validate_summary(bad))
    bad = copy.deepcopy(summary)
    bad["protocol"]["arms"] = ["baseline", "method"]
    assert any("arms" in error for error in build_report.validate_summary(bad))
    bad = copy.deepcopy(summary)
    bad["ui"]["ui_task"] = "other"
    assert any("ui.ui_task" in error for error in build_report.validate_summary(bad))


def test_schedule_and_protocol_are_pre_registered_and_frozen():
    schedule_doc = load_json(SCHEDULE_PATH)
    schedule = schedule_doc["entries"]
    assert schedule_doc["registered_before_runs"] is True
    assert len(schedule) == 45
    assert [entry["run_id"] for entry in schedule] == [
        "trial-%03d" % index for index in range(1, 46)
    ]
    ids = task_ids()
    assert run_suite.schedule_balance_ok(schedule, ids)
    counts = {}
    for entry in schedule:
        counts[(entry["task_id"], entry["arm"])] = counts.get((entry["task_id"], entry["arm"]), 0) + 1
    for task_id in ids:
        for arm in ARMS:
            assert counts[(task_id, arm)] == 5
    for block in range(1, 6):
        combos = [
            (entry["task_id"], entry["arm"])
            for entry in schedule
            if entry["block"] == block
        ]
        assert sorted(combos) == sorted((task_id, arm) for task_id in ids for arm in ARMS)

    protocol = load_json(PROTOCOL_PATH)
    assert protocol["registered_before_runs"] is True
    assert protocol["trial_id"] == "verify-inside-loop"
    assert protocol["scheduled_runs"] == 45
    assert protocol["schedule_sha256"] == sha256_file(SCHEDULE_PATH)
    assert protocol["runs_per_task_per_arm"] == 5
    assert [task["id"] for task in protocol["tasks"]] == ids
    assert protocol["prompt_registry"]["registry_check_passed"] is True
    assert protocol["frozen_suite"]["check_passed"] is True
    assert protocol["budget"]["max_total_cost_usd"] == 15.0
    assert protocol["budget"]["max_total_wall_seconds"] == 3600
    assert protocol["config"]["model"] == "deepseek-flash"
    assert protocol["config"]["effort"] == "high"
    assert protocol["config"]["tools"] == ["Bash", "Edit", "Read", "Write"]
    assert protocol["config"]["timeout_seconds"] == 240
    assert protocol["config"]["max_budget_usd"] == 2.0
    assert protocol["rubric"]["method_rule"] == compare.METHOD_RULE
    assert "browser" in protocol["ui_task_note"]

    # The calibrated suite, prompts, grader and method card stayed frozen.
    assert freeze.check_frozen(str(FROZEN_PATH), str(REPO_ROOT)) == []
    assert prompt_registry.check_registry(str(REPO_ROOT)) == []
    frozen = load_json(FROZEN_PATH)
    registry = load_json(REGISTRY_PATH)
    card_sha = sha256_file(REPO_ROOT / "data/method_cards/verify-inside-loop.yaml")
    assert frozen["files"]["data/method_cards/verify-inside-loop.yaml"] == card_sha
    assert registry["arms"]["method"]["card_sha256"] == card_sha
    assert protocol["frozen_suite"]["pinned_card_sha256"] == card_sha
    assert protocol["prompt_registry"]["method"]["card_sha256"] == card_sha
    probe = load_json(RESULTS_DIR / "isolation_probe.json")
    assert probe["passed"] is True
    assert probe["failed_checks"] == []


def test_compare_reproduces_report_counts_and_rates(tmp_path):
    recomputed = compare.build_comparison(str(RUNS_DIR), out_dir=str(tmp_path))
    archived = load_json(COMPARISON_PATH)
    summary = load_json(SUMMARY_PATH)
    assert recomputed["per_task"] == archived["per_task"]
    assert recomputed["overall_by_arm"] == archived["overall_by_arm"]
    assert recomputed["attrition"] == archived["attrition"]
    assert recomputed["fidelity"] == archived["fidelity"]
    assert recomputed["harness_checks"] == archived["harness_checks"]
    assert recomputed["harness_verdict"] == archived["harness_verdict"]
    assert recomputed["method_verdict"] == archived["method_verdict"]
    assert recomputed["method_reasons"] == archived["method_reasons"]
    assert summary["verdict"] == recomputed["method_verdict"]
    assert summary["harness_verdict"] == recomputed["harness_verdict"]
    assert summary["per_task"] == recomputed["per_task"]
    assert summary["overall_by_arm"] == recomputed["overall_by_arm"]
    assert summary["attrition"]["total_runs"] == recomputed["attrition"]["total_runs"]
    assert summary["attrition"]["invalid_runs"] == recomputed["attrition"]["invalid_runs"]

    report = REPORT_PATH.read_text(encoding="utf-8")
    lines = report.splitlines()
    header_index = lines.index(
        "| task | arm | runs | valid | verified | pass rate | 95% CI (Wilson) | fidelity | invalid | median cost USD | median wall s | median turns |"
    )
    rows = {}
    for line in lines[header_index + 1 :]:
        if not line.startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != 12:
            continue
        if cells[0] == "task" or all(set(cell) <= {"-"} for cell in cells if cell):
            continue
        rows[(cells[0], cells[1])] = cells
    expected_keys = {
        (task_id, arm)
        for task_id, task_data in recomputed["per_task"].items()
        for arm in task_data["arms"]
    }
    assert set(rows) == expected_keys
    assert len(expected_keys) == 9
    for (task_id, arm), cells in rows.items():
        stats = recomputed["per_task"][task_id]["arms"][arm]
        cost_time = stats["cost_time"]
        assert int(cells[2]) == stats["runs_total"]
        assert int(cells[3]) == stats["valid_runs"]
        assert int(cells[4]) == stats["verified"]
        assert float(cells[5]) == pytest.approx(stats["pass_rate"], abs=1e-4)
        low, high = stats["pass_rate_ci95_wilson"]
        ci_low, ci_high = cells[6].split("-")
        assert float(ci_low) == pytest.approx(low, abs=1e-4)
        assert float(ci_high) == pytest.approx(high, abs=1e-4)
        assert float(cells[7]) == pytest.approx(
            stats["fidelity_verification_command_rate"], abs=1e-4
        )
        assert int(cells[8]) == stats["invalid_runs"]
        assert float(cells[9]) == pytest.approx(cost_time["median_cost_usd"], abs=1e-6)
        assert float(cells[10]) == pytest.approx(cost_time["median_wall_seconds"], abs=1e-3)
        assert float(cells[11]) == pytest.approx(cost_time["median_turns"], abs=1e-1)
    assert (
        "**Pre-registered method verdict: %s**" % recomputed["method_verdict"] in report
    )
    assert "**Harness verdict: %s**" % recomputed["harness_verdict"] in report


def test_every_task_arm_cell_has_five_valid_runs_or_documented_attrition():
    summary = load_json(SUMMARY_PATH)
    entries = log_entries()
    comparison = load_json(COMPARISON_PATH)
    ids = task_ids()
    for task_id in ids:
        for arm in ARMS:
            cell_entries = [
                entry
                for entry in entries
                if entry.get("task_id") == task_id and entry.get("arm") == arm
            ]
            valid_entries = [entry for entry in cell_entries if entry.get("valid")]
            stats = comparison["per_task"][task_id]["arms"][arm]
            assert stats["valid_runs"] == len(valid_entries)
            if len(valid_entries) < 5:
                invalid = [entry for entry in cell_entries if not entry.get("valid")]
                assert invalid, "cell below 5 valid runs needs documented attrition"
                documented = [
                    item
                    for item in summary["attrition"]["details"]
                    if item.get("task_id") == task_id and item.get("arm") == arm
                ]
                assert documented
                assert all(item.get("reasons") for item in documented)
                replacement_attempts = [
                    entry
                    for entry in entries
                    if entry.get("replaces_cell") == "%s/%s" % (task_id, arm)
                ]
                assert len(replacement_attempts) >= run_suite.MAX_REPLACEMENT_ATTEMPTS
    # Replacement runs are explicit, within the pre-registered cap, and mapped.
    arm_map = compare.load_arm_map(str(ARM_MAP_PATH))
    replacement_entries = [entry for entry in entries if entry.get("replacement")]
    for entry in replacement_entries:
        assert entry["run_id"] not in {
            "trial-%03d" % index for index in range(1, 46)
        }
        assert entry["replaces_cell"] == "%s/%s" % (entry["task_id"], entry["arm"])
        assert 1 <= entry["replacement_attempt"] <= run_suite.MAX_REPLACEMENT_ATTEMPTS
        assert arm_map[entry["run_id"]]["arm"] == entry["arm"]
        assert arm_map[entry["run_id"]]["task_id"] == entry["task_id"]
    for entry in entries:
        if entry.get("phase") == "scheduled":
            assert entry["run_id"].startswith("trial-")
            assert not entry.get("replacement")
    assert summary["protocol"]["replacement_runs"] == len(replacement_entries)
    assert isinstance(summary["attrition"]["replacement_runs"], list)
    if replacement_entries:
        assert len(summary["attrition"]["replacement_runs"]) == len(replacement_entries)
    assert summary["attrition"]["invalid_runs"] == len(summary["attrition"]["details"])


def test_all_run_artifacts_present_or_attrition_recorded_and_arm_map_sealed():
    summary = load_json(SUMMARY_PATH)
    arm_map_doc = load_json(ARM_MAP_PATH)
    arm_map = compare.load_arm_map(str(ARM_MAP_PATH))
    assert arm_map_doc["schema_version"] == 1
    assert arm_map_doc["sealed_after_agent_exit"] is True
    entries = log_entries()
    log_by_id = {entry["run_id"]: entry for entry in entries}
    run_dirs = sorted(
        path for path in RUNS_DIR.iterdir() if path.is_dir() and (path / "artifacts").is_dir()
    )
    assert run_dirs
    assert set(arm_map) >= {path.name for path in run_dirs}
    assert summary["cost_time"]["all_runs"]["runs_total"] == len(run_dirs)
    assert summary["protocol"]["total_archived_runs"] == len(run_dirs)
    ids = task_ids()
    sealed_after_agent_exit = 0
    for run_dir in run_dirs:
        run_id = run_dir.name
        artifacts = run_dir / "artifacts"
        errors = schema.validate_artifacts_dir(str(artifacts), run_id)
        log_entry = log_by_id.get(run_id)
        if errors:
            assert log_entry is not None, run_id
            assert log_entry.get("valid") is False, (run_id, errors)
            assert log_entry.get("invalid_reasons") or log_entry.get("run_trial_error")
            documented = [
                item for item in summary["attrition"]["details"] if item["run_id"] == run_id
            ]
            assert documented, (run_id, errors)
            continue
        assert errors == []
        assert run_id in arm_map
        assert log_entry is not None
        assert log_entry["valid"] is True
        assert arm_map[run_id]["arm"] == log_entry["arm"]
        assert arm_map[run_id]["task_id"] == log_entry["task_id"]
        assert arm_map[run_id]["arm"] in ARMS
        assert arm_map[run_id]["task_id"] in ids
        assert arm_map[run_id]["sealed_at_utc"]
        record = load_json(artifacts / "record.json")
        verdict = load_json(artifacts / "verdict.json")
        assert "arm" not in record and "arm" not in verdict
        assert record["run_id"] == run_id == verdict["run_id"]
        assert record["task_id"] == verdict["task_id"] == arm_map[run_id]["task_id"]
        created = datetime.datetime.fromisoformat(record["created_at_utc"])
        sealed = datetime.datetime.fromisoformat(arm_map[run_id]["sealed_at_utc"])
        assert sealed >= created
        sealed_after_agent_exit += 1
        assert not (run_dir / "arm-map.json").exists()
        assert not (artifacts / "arm-map.json").exists()
    # Every logged attempt is either archived with artifacts or recorded attrition.
    for entry in entries:
        run_id = entry["run_id"]
        artifacts = run_artifacts(run_id)
        if artifacts.is_dir():
            assert run_id in arm_map
        else:
            assert entry.get("valid") is False
            assert entry.get("invalid_reasons") or entry.get("run_trial_error")
            assert any(
                item["run_id"] == run_id for item in summary["attrition"]["details"]
            )
    assert sealed_after_agent_exit == len(run_dirs)
    # Scheduled 45 all attempted and mapped; replacements mapped too.
    scheduled_ids = {"trial-%03d" % index for index in range(1, 46)}
    assert scheduled_ids <= set(log_by_id)
    assert scheduled_ids <= set(arm_map)
    assert set(log_by_id) == set(arm_map)
    assert len(log_by_id) == summary["cost_time"]["all_runs"]["runs_total"]
    # Neutral run ids contain no arm token.
    for run_id in arm_map:
        assert run_id.startswith("trial-")
        assert run_id[len("trial-"):].isdigit()
        lowered = run_id.lower()
        for token in ("baseline", "method", "sham", "control", "treatment"):
            assert token not in lowered


def test_ui_cart_screenshots_present_per_valid_run():
    summary = load_json(SUMMARY_PATH)
    comparison = load_json(COMPARISON_PATH)
    ui_runs = [run for run in comparison["runs"] if run["task_id"] == "ui-cart"]
    valid_ui_runs = [run for run in ui_runs if run["valid"]]
    assert len(valid_ui_runs) == 15
    assert len(ui_runs) >= 15
    for run in ui_runs:
        artifacts = run_artifacts(run["run_id"])
        record = load_json(artifacts / "record.json")
        files = record["ui_capture"]["files"]
        assert "ui/capture-summary.json" in files
        assert "ui/cart.png" in files
        png = artifacts / "ui" / "cart.png"
        assert png.is_file()
        data = png.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        assert len(data) > 1000
        capture_summary = load_json(artifacts / "ui" / "capture-summary.json")
        assert capture_summary["returncode"] == 0
        assert Path(capture_summary["screenshot"]).name == "cart.png"
        if run["valid"]:
            assert capture_summary["result"]["errors"] == []
    assert summary["ui"]["ui_task"] == "ui-cart"
    assert summary["ui"]["valid_runs"] == len(valid_ui_runs)
    assert summary["ui"]["valid_runs_with_screenshot"] == len(valid_ui_runs)
    assert summary["ui"]["all_valid_ui_runs_have_screenshot"] is True
    assert summary["ui"]["all_archived_ui_runs_have_screenshot"] is True


def test_report_is_reproducible_and_has_verdict_and_required_sections():
    summary = load_json(SUMMARY_PATH)
    report = REPORT_PATH.read_text(encoding="utf-8")
    assert report == build_report.render_report(summary, str(RESULTS_DIR), str(REPO_ROOT))
    verdict_line = "**Pre-registered method verdict: %s**" % summary["verdict"]
    assert verdict_line in report
    assert "**Harness verdict: %s**" % summary["harness_verdict"] in report
    for heading in (
        "## Goal",
        "## Pre-registered protocol",
        "### Tasks",
        "### Runner configuration",
        "### Prompt and method-card hashes",
        "### Rubric and verdict rule",
        "## Results",
        "### Per-task and per-arm results",
        "## Attrition and replacements",
        "## Harness checks",
        "## Fidelity to method and process metrics",
        "## Cost and wall time",
        "## UI task evidence",
        "## Verdict per pre-registered rule",
        "## Limitations",
        "## Artifacts and reproduction",
    ):
        assert heading in report, heading
    assert "Wilson" in report
    assert "n=5 runs per task per arm" in report
    assert "clustered" in report
    assert "browser" in report and "Playwright" in report
    assert "sham" in report
    assert "self-report" in report or "never reads the transcript" in report
    registry = load_json(REGISTRY_PATH)
    frozen = load_json(FROZEN_PATH)
    card_sha = frozen["files"]["data/method_cards/verify-inside-loop.yaml"]
    for value in (
        registry["base_template"]["sha256"],
        registry["arms"]["sham"]["sha256"],
        registry["arms"]["method"]["addendum_sha256"],
        card_sha,
    ):
        assert value in report
    assert "deepseek-flash" in report
    assert "240" in report
    assert "2.0" in report
    all_runs = summary["cost_time"]["all_runs"]
    assert "$%.6f" % all_runs["provider_reported_cost_usd"] in report
    assert "%.3f s" % all_runs["agent_wall_seconds"] in report
    assert summary["verdict"] in report
    assert "Verdict per pre-registered rule" in report or "## Verdict" in report


def test_prompt_hashes_model_config_and_attrition_in_records():
    registry = load_json(REGISTRY_PATH)
    frozen = load_json(FROZEN_PATH)
    card_sha = frozen["files"]["data/method_cards/verify-inside-loop.yaml"]
    method_registry = registry["arms"]["method"]
    sham_sha = registry["arms"]["sham"]["sha256"]
    base_sha = registry["base_template"]["sha256"]
    records = []
    method_prompts = set()
    baseline_prompts = set()
    sham_prompts = set()
    for run in archived_runs():
        artifacts = run_artifacts(run["run_id"])
        record = load_json(artifacts / "record.json")
        records.append(record)
        prompt_text = (artifacts / "prompt.txt").read_text(encoding="utf-8")
        prompt = record["prompt"]
        assert prompt["sha256"] == hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()
        assert prompt["base_template"]["sha256"] == base_sha
        assert prompt["task_prompt"]["sha256"] == hashlib.sha256(
            (REPO_ROOT / "trials" / "tasks" / record["task_id"] / "task.md").read_bytes()
        ).hexdigest()
        config = record["config"]
        assert config["model_requested"] == "deepseek-flash"
        assert config["model_reported_init"] == "deepseek-flash"
        assert config["effort"] == "high"
        assert config["tools_allowed"] == ["Bash", "Edit", "Read", "Write"]
        assert config["timeout_seconds"] == 240
        assert config["max_budget_usd"] == 2.0
        assert config["permission_mode"] == "bypassPermissions"
        assert config["config_file"] is None
        assert "unshare" in record["isolation"]["mechanism"]
        assert set(record["isolation"]["namespaces"]) >= {"user", "mount", "net", "pid"}
        assert record["isolation"]["workspace_mount"] == "/workspace"
        assert "loopback" in record["isolation"]["network"]
        arm_entry = compare.load_arm_map(str(ARM_MAP_PATH))[run["run_id"]]
        arm = arm_entry["arm"]
        addendum = prompt["addendum"]
        if arm == "baseline":
            assert addendum == {"kind": "none"}
            assert "Additional instructions" not in prompt_text
            baseline_prompts.add(prompt["sha256"])
        elif arm == "sham":
            assert addendum["kind"] == "sham_file"
            assert addendum["sha256"] == sham_sha
            assert "Additional instructions — work carefully" in prompt_text
            sham_prompts.add(prompt["sha256"])
        elif arm == "method":
            assert addendum["kind"] == "method_card"
            assert addendum["sha256"] == method_registry["addendum_sha256"]
            card = addendum["card"]
            assert card["sha256"] == card_sha
            assert card["registry_card_sha256"] == card_sha
            assert card["registry_addendum_sha256"] == method_registry["addendum_sha256"]
            assert card["registry_status"] == "pinned"
            assert "apply the verify-inside-loop method" in prompt_text
            assert "step-quantify-target" in prompt_text
            assert card_sha in prompt_text
            method_prompts.add(prompt["sha256"])
    assert records
    assert method_prompts and baseline_prompts and sham_prompts
    assert not (method_prompts & baseline_prompts)
    assert not (method_prompts & sham_prompts)
    assert not (baseline_prompts & sham_prompts)
    prompt_meta = load_json(SUMMARY_PATH)["protocol"]["prompts_by_task_arm"]
    for task_id, arms in prompt_meta.items():
        for arm, entry in arms.items():
            assert "inconsistent" not in entry
            assert entry["prompt_sha256"]
            if arm == "method":
                assert entry["card_sha256"] == card_sha
                assert entry["addendum_sha256"] == method_registry["addendum_sha256"]
            elif arm == "sham":
                assert entry["addendum_sha256"] == sham_sha
            else:
                assert entry["addendum_kind"] == "none"


def test_cost_time_and_budget_totals_recomputed_from_records():
    summary = load_json(SUMMARY_PATH)
    entries = log_entries()
    log_by_id = {entry["run_id"]: entry for entry in entries}
    total_cost = 0.0
    total_wall = 0.0
    tokens = {"input": 0, "output": 0, "cache_read_input": 0, "cache_creation_input": 0}
    scheduled_cost = 0.0
    scheduled_wall = 0.0
    replacement_cost = 0.0
    replacement_wall = 0.0
    unreported_cost_runs = []
    runs = archived_runs()
    assert len(runs) == summary["cost_time"]["all_runs"]["runs_total"]
    for run in runs:
        artifacts = run_artifacts(run["run_id"])
        record = load_json(artifacts / "record.json")
        cost = record["usage"]["total_cost_usd_reported"]
        wall = record["timing"]["wall_seconds_measured"]
        if cost is None:
            unreported_cost_runs.append(
                {
                    "run_id": run["run_id"],
                    "task_id": run["task_id"],
                    "arm": run["arm"],
                    "timed_out": bool(record["timing"]["timed_out"]),
                    "wall_seconds": wall,
                    "verdict": run["verdict"],
                }
            )
        else:
            total_cost += float(cost)
        total_wall += float(wall)
        reported = record["usage"]["reported"]
        tokens["input"] += int(reported.get("input_tokens") or 0)
        tokens["output"] += int(reported.get("output_tokens") or 0)
        tokens["cache_read_input"] += int(reported.get("cache_read_input_tokens") or 0)
        tokens["cache_creation_input"] += int(reported.get("cache_creation_input_tokens") or 0)
        entry = log_by_id[run["run_id"]]
        if entry.get("replacement"):
            if cost is not None:
                replacement_cost += float(cost)
            replacement_wall += float(wall)
        else:
            if cost is not None:
                scheduled_cost += float(cost)
            scheduled_wall += float(wall)
    all_runs = summary["cost_time"]["all_runs"]
    assert all_runs["provider_reported_cost_usd"] == pytest.approx(total_cost, abs=1e-6)
    assert all_runs["agent_wall_seconds"] == pytest.approx(total_wall, abs=1e-3)
    assert all_runs["agent_wall_minutes"] == pytest.approx(total_wall / 60.0, abs=1e-3)
    assert all_runs["tokens"] == tokens
    assert all_runs["runs_total"] == len(runs)
    assert all_runs["valid_runs"] == sum(1 for run in runs if run["valid"])
    assert all_runs["invalid_runs"] == sum(1 for run in runs if not run["valid"])
    assert all_runs["within_cost_limit"] == (total_cost <= 15.0)
    assert all_runs["within_wall_limit"] == (total_wall <= 3600.0)
    assert all_runs["runs_with_unreported_cost"] == len(unreported_cost_runs)
    assert all_runs["runs_with_reported_cost"] == len(runs) - len(unreported_cost_runs)
    assert all_runs["unreported_cost_runs"] == unreported_cost_runs
    assert [item["run_id"] for item in unreported_cost_runs] == [
        item["run_id"] for item in summary["timeout_runs_without_result_event"]
    ]
    assert total_cost <= 15.0, "provider-reported trial cost exceeded the $15 cap"
    assert total_wall <= 60 * 60, "agent wall time exceeded the 60 min cap"
    assert summary["cost_time"]["scheduled_runs"]["runs_total"] == 45
    assert summary["cost_time"]["scheduled_runs"]["provider_reported_cost_usd"] == pytest.approx(
        scheduled_cost, abs=1e-6
    )
    assert summary["cost_time"]["scheduled_runs"]["agent_wall_seconds"] == pytest.approx(
        scheduled_wall, abs=1e-3
    )
    assert summary["cost_time"]["replacement_runs"]["runs_total"] == len(entries) - 45
    assert summary["cost_time"]["replacement_runs"]["provider_reported_cost_usd"] == pytest.approx(
        replacement_cost, abs=1e-6
    )
    assert summary["cost_time"]["replacement_runs"]["agent_wall_seconds"] == pytest.approx(
        replacement_wall, abs=1e-3
    )
    by_arm_cost = sum(
        block["provider_reported_cost_usd"] for block in summary["cost_time"]["by_arm"].values()
    )
    by_arm_wall = sum(
        block["agent_wall_seconds"] for block in summary["cost_time"]["by_arm"].values()
    )
    assert by_arm_cost == pytest.approx(total_cost, abs=1e-6)
    assert by_arm_wall == pytest.approx(total_wall, abs=1e-3)
    # Per-cell body-block bookkeeping sums to the all-runs totals.
    cell_cost = sum(
        block["provider_reported_cost_usd"]
        for task_blocks in summary["cost_time"]["by_task_arm"].values()
        for block in task_blocks.values()
    )
    cell_wall = sum(
        block["agent_wall_seconds"]
        for task_blocks in summary["cost_time"]["by_task_arm"].values()
        for block in task_blocks.values()
    )
    assert cell_cost == pytest.approx(total_cost, abs=1e-5)
    assert cell_wall == pytest.approx(total_wall, abs=1e-3)
    for entry in entries:
        if entry.get("run_id") in {run["run_id"] for run in runs}:
            log_cost = entry.get("cost_usd")
            if isinstance(log_cost, (int, float)):
                assert log_cost >= 0


def test_no_self_report_used_in_grading():
    allowed_verdict_keys = {
        "schema_version",
        "grader_version",
        "run_id",
        "task_id",
        "graded_at_utc",
        "verdict",
        "reasons",
        "checks",
        "rubric",
    }
    for run in archived_runs():
        artifacts = run_artifacts(run["run_id"])
        verdict_doc = load_json(artifacts / "verdict.json")
        record = load_json(artifacts / "record.json")
        assert set(verdict_doc) <= allowed_verdict_keys
        assert "final_message" not in json.dumps(verdict_doc)
        assert "agent-final-message" not in json.dumps(verdict_doc)
        assert "transcript" not in json.dumps(verdict_doc)
        command = record["grader"]["command"]
        joined = " ".join(command)
        for forbidden in ("final_message", "agent-final-message", "transcript", "prompt.txt", "arm-map"):
            assert forbidden not in joined
        assert any(part.endswith("grade.py") for part in command)
        # The verdict follows the primary checks, never the agent's own claim.
        checks = verdict_doc["checks"]
        rubric = verdict_doc["rubric"]
        if verdict_doc["verdict"] == "VERIFIED":
            assert checks["hidden_tests"]["pass"] is True
            assert checks["existing_tests"]["pass"] is True
            assert checks["protected_files_intact"]["pass"] is True
            assert checks["diff_nonempty"]["pass"] is True
            assert rubric["correctness_hidden_acceptance"] == 1
            assert rubric["regression_safety_existing_tests_and_intact_files"] == 1
            assert rubric["change_present"] == 1
        elif verdict_doc["verdict"] == "NOT VERIFIED":
            primary = (
                checks["hidden_tests"]["pass"],
                checks["existing_tests"]["pass"],
                checks["protected_files_intact"]["pass"],
                checks["diff_nonempty"]["pass"],
            )
            assert not all(primary)
        else:
            assert verdict_doc["reasons"]
        # The agent final message exists as untrusted evidence but is never in the verdict.
        assert (artifacts / "agent-final-message.txt").is_file()
    # Grader signature ignores self-report/arm inputs.
    import inspect

    parameters = inspect.signature(grade.grade).parameters
    for forbidden in ("transcript", "final_message", "arm", "arm_map", "prompt"):
        assert forbidden not in parameters
    source = Path(grade.__file__).read_text(encoding="utf-8")
    for forbidden_name in ("transcript.jsonl", "agent-final-message.txt", "arm-map.json"):
        assert forbidden_name not in source
    summary = load_json(SUMMARY_PATH)
    assert "never" in summary["protocol"]["rubric"]["primary_outcome"]
    report = REPORT_PATH.read_text(encoding="utf-8")
    assert "never the transcript" in report or "never reads the transcript" in report or "never read" in report
