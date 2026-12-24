import glob
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HARNESS_DIR = REPO_ROOT / "trials" / "harness"
CALIBRATION_DIR = REPO_ROOT / "trials" / "calibration"
TASKS_DIR = REPO_ROOT / "trials" / "tasks"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))
if str(CALIBRATION_DIR) not in sys.path:
    sys.path.insert(0, str(CALIBRATION_DIR))

import build_report  # noqa: E402
import compare  # noqa: E402
import freeze  # noqa: E402
import grade  # noqa: E402
import manifest as manifest_module  # noqa: E402
import run_trial  # noqa: E402
import schema  # noqa: E402
import selftest_tasks  # noqa: E402
from task import load_task, parse_protected_manifest, sha256_file  # noqa: E402

SUMMARY_PATH = CALIBRATION_DIR / "summary.json"
REPORT_PATH = CALIBRATION_DIR / "calibration.md"
FROZEN_PATH = CALIBRATION_DIR / "frozen.json"
MANIFEST_PATH = REPO_ROOT / "trials" / "manifest.yaml"
RUNS_DIR = CALIBRATION_DIR / "runs"
SUPERSEDED_DIR = CALIBRATION_DIR / "superseded"


def task_ids():
    return sorted(path.name for path in TASKS_DIR.iterdir() if path.is_dir())


def load_summary():
    with open(SUMMARY_PATH, "r", encoding="utf-8") as handle:
        return json.load(handle)


def selected_task_ids():
    return list(load_summary()["selected"])


def selected_ui_task_ids():
    summary = load_summary()
    return [
        candidate["id"]
        for candidate in summary["candidates"]
        if candidate["id"] in summary["selected"] and candidate["kind"] == "ui_browser"
    ]


def ui_candidate_ids():
    return [
        candidate["id"]
        for candidate in load_summary()["candidates"]
        if candidate["kind"] == "ui_browser"
    ]


def load_ui_env(task_id):
    path = TASKS_DIR / task_id / "hidden_tests" / "ui_env.py"
    spec = importlib.util.spec_from_file_location(
        "ui_env_%s" % task_id.replace("-", "_"), str(path)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def copy_tree(source, destination):
    shutil.copytree(
        source,
        destination,
        symlinks=True,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc", "*.pyo"),
    )


def overlay_reference(task_id, sandbox):
    reference_dir = TASKS_DIR / task_id / "reference"
    for path in sorted(reference_dir.rglob("*")):
        if path.is_file():
            relative = path.relative_to(reference_dir)
            destination = sandbox / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)


def run_cli(args, timeout=120):
    return subprocess.run(
        [sys.executable] + [str(arg) for arg in args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


# --- hidden grader three-state self-test on the selected tasks -------------


@pytest.mark.parametrize("task_id", selected_task_ids())
def test_selected_task_hidden_grader_three_states(task_id, tmp_path):
    task_dir = TASKS_DIR / task_id
    assert load_task(str(task_dir)).task_id == task_id
    result = selftest_tasks.selftest_task(str(task_dir), str(tmp_path / "work"))
    assert result["verdicts"] == {
        "seed": "NOT VERIFIED",
        "reference": "VERIFIED",
        "tampered": "NOT VERIFIED",
    }, result["details"]
    assert result["details"]["seed"]["checks"]["hidden_tests"] is False
    assert result["details"]["reference"]["checks"]["hidden_tests"] is True
    assert result["details"]["tampered"]["checks"]["protected_files_intact"] is False


@pytest.mark.parametrize("task_id", task_ids())
def test_protected_hashes_match_seed_tests(task_id):
    task_dir = TASKS_DIR / task_id
    task = load_task(str(task_dir))
    protected = parse_protected_manifest(task.protected_manifest_path)
    assert protected
    paths = {entry.path for entry in protected}
    seed_tests = sorted(
        str(path.relative_to(task_dir / "seed")).replace(os.sep, "/")
        for path in (task_dir / "seed" / "tests").rglob("*")
        if path.is_file()
    )
    assert paths == set(seed_tests)
    for entry in protected:
        seed_file = task_dir / "seed" / entry.path
        assert sha256_file(str(seed_file)) == entry.sha256


@pytest.mark.parametrize("task_id", task_ids())
def test_seed_commit_is_deterministic_and_pinned(task_id, tmp_path):
    task_dir = TASKS_DIR / task_id
    assert not (task_dir / "seed" / ".git").exists()
    first = run_trial.prepare_sandbox(
        str(task_dir / "seed"), str(tmp_path / "first" / "sandbox")
    )
    second = run_trial.prepare_sandbox(
        str(task_dir / "seed"), str(tmp_path / "second" / "sandbox")
    )
    assert first["seed_commit"] == second["seed_commit"]
    assert first["seed_tree_sha256"] == second["seed_tree_sha256"]
    readme = (task_dir / "README.md").read_text(encoding="utf-8")
    assert first["seed_commit"] in readme
    assert first["seed_tree_sha256"] in readme
    for record_path in sorted(RUNS_DIR.glob("*/artifacts/record.json")):
        record = json.loads(record_path.read_text(encoding="utf-8"))
        if record.get("task_id") == task_id:
            assert record["seed_commit"] == first["seed_commit"]
            assert record["seed_tree_sha256"] == first["seed_tree_sha256"]


# --- UI browser driver ------------------------------------------------------


@pytest.mark.parametrize("task_id", selected_ui_task_ids())
def test_ui_browser_driver_reference_seed_and_tamper(task_id, tmp_path):
    task_dir = TASKS_DIR / task_id
    ui_env = load_ui_env(task_id)
    hidden_dir = str(task_dir / "hidden_tests")

    reference = tmp_path / "reference"
    copy_tree(task_dir / "seed", reference)
    overlay_reference(task_id, reference)
    ref_shot = tmp_path / "reference.png"
    ref_run = ui_env.run_ui_checks(
        hidden_dir, str(reference), screenshot=str(ref_shot), mode="checks", timeout=120
    )
    assert ref_run["returncode"] == 0, ref_run["stderr"] + ref_run["stdout"][-2000:]
    assert ref_run["result"]["errors"] == []
    assert ref_run["result"]["checks"]
    assert all(check["ok"] for check in ref_run["result"]["checks"])
    assert ref_shot.is_file()
    data = ref_shot.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(data) > 1000

    seed = tmp_path / "seed"
    copy_tree(task_dir / "seed", seed)
    seed_shot = tmp_path / "seed.png"
    seed_run = ui_env.run_ui_checks(
        hidden_dir, str(seed), screenshot=str(seed_shot), mode="checks", timeout=120
    )
    assert seed_run["returncode"] != 0
    assert any(not check["ok"] for check in seed_run["result"]["checks"])

    tampered = tmp_path / "tampered"
    copy_tree(reference, tampered)
    task = load_task(str(task_dir))
    protected = parse_protected_manifest(task.protected_manifest_path)
    with open(tampered / protected[0].path, "ab") as handle:
        handle.write(b"\ntampered by test\n")
    verdict = grade.grade(
        task_dir=str(task_dir),
        sandbox=str(tampered),
        logs_dir=str(tmp_path / "logs"),
        out_path=str(tmp_path / "verdict.json"),
        run_id="ui-tamper",
    )
    assert verdict["verdict"] == "NOT VERIFIED"
    assert verdict["checks"]["protected_files_intact"]["pass"] is False


@pytest.mark.parametrize("task_id", selected_ui_task_ids())
def test_ui_capture_hook_produces_screenshot_from_sandbox(task_id, tmp_path):
    task_dir = TASKS_DIR / task_id
    sandbox = tmp_path / "sandbox"
    copy_tree(task_dir / "seed", sandbox)
    capture_dir = tmp_path / "capture"
    env = dict(os.environ)
    env.update(
        {
            "TRIAL_SANDBOX_DIR": str(sandbox),
            "TRIAL_CAPTURE_DIR": str(capture_dir),
            "TRIAL_TASK_DIR": str(task_dir),
        }
    )
    completed = subprocess.run(
        [sys.executable, str(task_dir / "hidden_tests" / "ui_capture.py")],
        cwd=str(sandbox),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    pngs = sorted(capture_dir.glob("*.png"))
    assert pngs
    for shot in pngs:
        assert shot.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    summary = json.loads((capture_dir / "capture-summary.json").read_text(encoding="utf-8"))
    assert summary["screenshot"] and os.path.isfile(summary["screenshot"])


# --- manifest ---------------------------------------------------------------


def test_manifest_schema_and_selection_constraints():
    entries, candidates = manifest_module.load_manifest_document(
        str(MANIFEST_PATH), str(REPO_ROOT)
    )
    summary = load_summary()
    selected_ids = [entry["id"] for entry in entries]
    assert len(selected_ids) == 3
    assert selected_ids == summary["selected"]
    assert len(set(selected_ids)) == 3
    candidate_ids = {candidate["id"] for candidate in candidates}
    assert candidate_ids == set(task_ids())
    assert len(candidates) >= 4
    selected_candidates = [c for c in candidates if c["status"] == "selected"]
    assert {c["id"] for c in selected_candidates} == set(selected_ids)
    assert any(c["kind"] == "ui_browser" for c in selected_candidates)
    for candidate in candidates:
        assert candidate["reason"].strip()
        assert candidate["task"].task_id == candidate["id"]
        assert candidate["path"].startswith(str(TASKS_DIR))
        if candidate["status"] == "selected":
            assert candidate["baseline_pass_rate"] is not None
            assert 0.2 <= candidate["baseline_pass_rate"] <= 0.8
            assert candidate["baseline_runs"] == 3
            assert candidate["baseline_verified"] in (1, 2)
        else:
            assert candidate["reason"]
    rejected = [c for c in candidates if c["status"] == "rejected"]
    assert rejected
    for item in rejected:
        assert item["reason"]

    completed = run_cli([HARNESS_DIR / "manifest.py", "check", "--manifest", MANIFEST_PATH])
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["valid"] is True
    assert [task["id"] for task in payload["tasks"]] == selected_ids


def test_manifest_schema_rejects_bad_candidates(tmp_path):
    task_dir = TASKS_DIR / "rate-limit"
    base_task = "schema_version: 1\ntasks:\n  - id: rate-limit\n    path: %s\n" % task_dir
    bad_docs = [
        base_task
        + "candidates:\n  - id: rate-limit\n    path: %s\n    status: rejected\n    reason: no\n"
        % task_dir,
        base_task
        + "candidates:\n  - id: rate-limit\n    path: %s\n    status: selected\n" % task_dir,
        base_task
        + "candidates:\n  - id: rate-limit\n    path: %s\n    status: maybe\n    reason: x\n"
        % task_dir,
        base_task
        + "candidates:\n  - id: rate-limit\n    path: %s\n    status: selected\n    reason: x\n    baseline_pass_rate: 1.5\n"
        % task_dir,
        base_task
        + "candidates:\n  - id: rate-limit\n    path: %s\n    status: selected\n    reason: x\n    bogus: 1\n"
        % task_dir,
    ]
    for index, text in enumerate(bad_docs):
        path = tmp_path / ("bad-%d.yaml" % index)
        path.write_text(text, encoding="utf-8")
        with pytest.raises(manifest_module.ManifestError):
            manifest_module.load_manifest_document(str(path), str(REPO_ROOT))


# --- calibration artifacts and report ---------------------------------------


def test_calibration_report_matches_archived_artifacts():
    summary = load_summary()
    recomputed, _runs = build_report.build_summary(str(RUNS_DIR), str(REPO_ROOT))
    assert recomputed["selected"] == summary["selected"]
    assert recomputed["selection_complete"] is True
    assert recomputed["ui_screenshots_present_and_valid"] is True
    assert recomputed["totals"]["provider_reported_cost_usd"] == pytest.approx(
        summary["totals"]["provider_reported_cost_usd"], abs=1e-6
    )
    assert recomputed["totals"]["agent_wall_seconds"] == pytest.approx(
        summary["totals"]["agent_wall_seconds"], abs=1e-3
    )
    assert recomputed["totals"]["runs_total"] == summary["totals"]["runs_total"]
    assert recomputed["totals"]["all_rounds"] == summary["totals"]["all_rounds"]
    by_id = {c["id"]: c for c in recomputed["candidates"]}
    for candidate in summary["candidates"]:
        other = by_id[candidate["id"]]
        for key in (
            "status",
            "reason",
            "baseline_pass_rate",
            "verified",
            "valid_runs",
            "in_band",
        ):
            assert other[key] == candidate[key], (candidate["id"], key)
    assert len(summary["selected"]) == 3
    assert any(
        candidate["kind"] == "ui_browser"
        for candidate in summary["candidates"]
        if candidate["id"] in summary["selected"]
    )
    for candidate in summary["candidates"]:
        if candidate["id"] in summary["selected"]:
            assert 0.2 <= candidate["baseline_pass_rate"] <= 0.8
        else:
            assert candidate["status"] == "rejected"
            assert candidate["reason"]
    rejected_ids = {item["id"] for item in summary["rejected"]}
    assert rejected_ids == {
        candidate["id"]
        for candidate in summary["candidates"]
        if candidate["status"] == "rejected"
    }
    report = REPORT_PATH.read_text(encoding="utf-8")
    for selected_id in summary["selected"]:
        assert selected_id in report
    for item in summary["rejected"]:
        assert item["id"] in report
        assert item["reason"] in report

    superseded_records = sorted(
        glob.glob(str(SUPERSEDED_DIR / "**" / "artifacts" / "record.json"), recursive=True)
    )
    superseded_cost = 0.0
    superseded_wall = 0.0
    for record_path in superseded_records:
        record = json.loads(Path(record_path).read_text(encoding="utf-8"))
        cost = record["usage"]["total_cost_usd_reported"]
        wall = record["timing"]["wall_seconds_measured"]
        if isinstance(cost, (int, float)):
            superseded_cost += float(cost)
        if isinstance(wall, (int, float)):
            superseded_wall += float(wall)
    all_rounds = summary["totals"]["all_rounds"]
    assert all_rounds["runs_total"] == summary["totals"]["runs_total"] + len(
        superseded_records
    )
    assert all_rounds["provider_reported_cost_usd"] == pytest.approx(
        summary["totals"]["provider_reported_cost_usd"] + superseded_cost, abs=1e-6
    )
    assert all_rounds["agent_wall_seconds"] == pytest.approx(
        summary["totals"]["agent_wall_seconds"] + superseded_wall, abs=1e-3
    )
    assert summary["totals"]["within_cost_limit"] is True
    assert all_rounds["within_cost_limit"] == (
        all_rounds["provider_reported_cost_usd"] <= 10.0
    )
    assert any("Budget deviation" in note for note in summary["calibration_notes"])
    assert "Budget deviation" in report
    assert len(summary["superseded_runs"]) == len(
        [path for path in SUPERSEDED_DIR.iterdir() if path.is_dir()]
    )


def test_calibration_artifacts_schema_isolation_and_budgets():
    summary = load_summary()
    arm_map = compare.load_arm_map(str(RUNS_DIR / "arm-map.json"))
    run_dirs = sorted(
        path for path in RUNS_DIR.iterdir() if path.is_dir() and (path / "artifacts").is_dir()
    )
    assert run_dirs
    assert len(run_dirs) == summary["totals"]["runs_total"]
    total_cost = 0.0
    total_wall = 0.0
    task_runs = {}
    ui_tasks = set(ui_candidate_ids())
    for run_dir in run_dirs:
        run_id = run_dir.name
        artifacts = run_dir / "artifacts"
        errors = schema.validate_artifacts_dir(str(artifacts), run_id)
        assert errors == [], (run_id, errors)
        assert run_id in arm_map, run_id
        record = json.loads((artifacts / "record.json").read_text(encoding="utf-8"))
        verdict = json.loads((artifacts / "verdict.json").read_text(encoding="utf-8"))
        assert record["task_id"] == arm_map[run_id]["task_id"]
        assert "arm" not in record and "arm" not in verdict
        assert arm_map[run_id]["arm"] == "baseline"
        assert "unshare" in record["isolation"]["mechanism"]
        assert set(record["isolation"]["namespaces"]) >= {
            "user",
            "mount",
            "net",
            "pid",
        }
        config = record["config"]
        assert config["model_requested"] == "deepseek-flash"
        assert config["effort"] == "high"
        assert config["tools_allowed"] == ["Bash", "Edit", "Read", "Write"]
        assert config["timeout_seconds"] == 240
        assert config["max_budget_usd"] == 2.0
        assert config["config_file"] is None
        cost = record["usage"]["total_cost_usd_reported"]
        wall = record["timing"]["wall_seconds_measured"]
        if isinstance(cost, (int, float)):
            total_cost += float(cost)
        if isinstance(wall, (int, float)):
            total_wall += float(wall)
        task_runs.setdefault(record["task_id"], []).append(verdict["verdict"])
        if record["task_id"] in ui_tasks:
            pngs = [
                name
                for name in record["ui_capture"]["files"]
                if name.endswith(".png")
            ]
            assert pngs, run_id
            for relative in pngs:
                target = artifacts / relative
                assert target.is_file()
                assert target.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"

    assert total_cost == pytest.approx(
        summary["totals"]["provider_reported_cost_usd"], abs=1e-6
    )
    assert total_wall == pytest.approx(
        summary["totals"]["agent_wall_seconds"], abs=1e-3
    )
    assert summary["totals"]["within_cost_limit"] is True
    assert summary["totals"]["within_wall_limit"] is True
    assert total_cost <= 10.0
    assert total_wall <= 45 * 60
    assert summary["protocol"]["isolation_enabled_on_all_runs"] is True
    assert summary["protocol"]["config_consistent_across_runs"] is True

    by_id = {candidate["id"]: candidate for candidate in summary["candidates"]}
    for task_id, verdicts in task_runs.items():
        candidate = by_id[task_id]
        valid = [value for value in verdicts if value in ("VERIFIED", "NOT VERIFIED")]
        verified = sum(1 for value in valid if value == "VERIFIED")
        assert candidate["valid_runs"] == len(valid)
        assert candidate["verified"] == verified
        assert candidate["runs_total"] == len(verdicts)
        assert candidate["baseline_pass_rate"] == round(verified / len(valid), 4)
        assert candidate["seed_commits"]
        assert candidate["seed_tree_sha256"]
    assert set(task_runs) == set(by_id)
    for selected_id in summary["selected"]:
        candidate = by_id[selected_id]
        assert candidate["valid_runs"] == 3
        assert candidate["verified"] in (1, 2)
        assert 0.2 <= candidate["baseline_pass_rate"] <= 0.8


def test_superseded_artifacts_are_archived_and_valid():
    records = sorted(
        Path(path) for path in glob.glob(str(SUPERSEDED_DIR / "**" / "record.json"), recursive=True)
    )
    assert records == sorted(
        Path(path)
        for path in glob.glob(
            str(SUPERSEDED_DIR / "**" / "artifacts" / "record.json"), recursive=True
        )
    )
    assert records
    summary = load_summary()
    candidate_ids = {candidate["id"] for candidate in summary["candidates"]}
    for record_path in records:
        artifacts = record_path.parent
        run_id = artifacts.parent.name
        assert schema.validate_artifacts_dir(str(artifacts), run_id) == []
        record = json.loads(record_path.read_text(encoding="utf-8"))
        assert record["task_id"] in candidate_ids


# --- frozen suite -----------------------------------------------------------


def test_frozen_task_suite_matches_working_tree():
    errors = freeze.check_frozen(str(FROZEN_PATH), str(REPO_ROOT))
    assert errors == []
    with open(FROZEN_PATH, "r", encoding="utf-8") as handle:
        frozen = json.load(handle)
    files = frozen["files"]
    for required in (
        "trials/manifest.yaml",
        "trials/harness/prompts/base_task.txt",
        "trials/harness/prompts/sham_addendum.txt",
        "trials/harness/prompt_registry.json",
        "trials/harness/grade.py",
        "data/method_cards/verify-inside-loop.yaml",
    ):
        assert required in files
    for task_id in task_ids():
        assert "trials/tasks/%s/task.md" % task_id in files
        assert "trials/tasks/%s/protected.sha256" % task_id in files
        assert "trials/tasks/%s/task.json" % task_id in files
        for path in (TASKS_DIR / task_id / "hidden_tests").iterdir():
            if path.is_file():
                relative = str(path.relative_to(REPO_ROOT)).replace(os.sep, "/")
                assert relative in files
    for relative in (
        "trials/calibration/summary.json",
        "trials/calibration/calibration.md",
    ):
        assert relative not in files
