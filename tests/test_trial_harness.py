import hashlib
import inspect
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HARNESS_DIR = REPO_ROOT / "trials" / "harness"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

import compare  # noqa: E402
import grade  # noqa: E402
import isolation  # noqa: E402
import manifest as manifest_module  # noqa: E402
import probe_isolation  # noqa: E402
import prompt_registry  # noqa: E402
import run_trial  # noqa: E402
import schema  # noqa: E402
import selftest_grader  # noqa: E402

CARD_PATH = REPO_ROOT / "data" / "method_cards" / "verify-inside-loop.yaml"


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_fake_cli(directory: Path, name="claude", mode="solve") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    reference = selftest_grader.REFERENCE_CORE
    if mode == "silent-failure":
        body = '''#!/usr/bin/env python3
import sys
if "--version" in sys.argv:
    print("fake-claude 0.1.0")
    sys.exit(0)
sys.exit(1)
'''
    else:
        solve_block = ""
        if mode == "solve":
            solve_block = (
                "target = os.path.join(os.getcwd(), 'calc', 'core.py')\n"
                "with open(target, 'w', encoding='utf-8') as handle:\n"
                "    handle.write(%r)\n" % reference
            )
        body = '''#!/usr/bin/env python3
import json, os, sys
if "--version" in sys.argv:
    print("fake-claude 0.1.0")
    sys.exit(0)
%s
def emit(event):
    print(json.dumps(event), flush=True)
emit({"type": "system", "subtype": "init", "model": "fake-model", "tools": ["Bash", "Edit", "Read", "Write"], "claude_code_version": "0.1.0", "session_id": "fake-session", "permissionMode": "bypassPermissions"})
emit({"type": "assistant", "message": {"id": "m1", "content": [{"type": "tool_use", "id": "t1", "name": "Edit", "input": {"file_path": "calc/core.py"}}]}})
emit({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "edited", "is_error": False}]}})
emit({"type": "assistant", "message": {"id": "m2", "content": [{"type": "tool_use", "id": "t2", "name": "Bash", "input": {"command": "python3 -m unittest discover -s tests -t . -v"}}]}})
emit({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t2", "content": "Ran 2 tests in 0.001s\\n\\nOK", "is_error": False}]}})
emit({"type": "result", "subtype": "success", "is_error": False, "result": "Done.", "num_turns": 2, "duration_ms": 120, "duration_api_ms": 100, "total_cost_usd": 0.012, "usage": {"input_tokens": 120, "output_tokens": 60, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}})
''' % solve_block
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)
    return path


def make_task(tmp_path: Path) -> Path:
    return Path(selftest_grader.build_fixture(str(tmp_path / "taskroot")))


def run_cli(args, cwd=REPO_ROOT, timeout=120):
    return subprocess.run(
        [sys.executable] + [str(arg) for arg in args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


# --- grader self-test -------------------------------------------------------


def test_grader_selftest_script_exact_three_verdicts(tmp_path):
    out_dir = tmp_path / "selftest-out"
    completed = run_cli([HARNESS_DIR / "selftest_grader.py", "--out-dir", out_dir])
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result["passed"] is True
    assert result["verdicts"] == {
        "seed": "NOT VERIFIED",
        "reference": "VERIFIED",
        "tampered": "NOT VERIFIED",
    }
    assert len(result["verdicts"]) == 3
    for name in ("seed", "reference", "tampered"):
        assert (out_dir / ("selftest-%s.verdict.json" % name)).is_file()


# --- prompt registry --------------------------------------------------------


def test_prompt_registry_hash_binding_and_tamper_detection(tmp_path):
    assert prompt_registry.check_registry(str(REPO_ROOT)) == []
    repo = tmp_path / "repo"
    for relative in (
        "trials/harness/prompts/base_task.txt",
        "trials/harness/prompts/sham_addendum.txt",
        "trials/harness/prompt_registry.json",
        "data/method_cards/verify-inside-loop.yaml",
    ):
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / relative, target)
    task_dir = tmp_path / "task"
    task_dir.mkdir()
    (task_dir / "task.md").write_text("Implement the widget.\n", encoding="utf-8")

    baseline = prompt_registry.build_prompt("baseline", str(task_dir), str(repo))
    sham = prompt_registry.build_prompt("sham", str(task_dir), str(repo))
    method = prompt_registry.build_prompt("method", str(task_dir), str(repo))
    assert baseline["metadata"]["addendum"] == {"kind": "none"}
    assert sham["metadata"]["addendum"]["kind"] == "sham_file"
    method_addendum = method["metadata"]["addendum"]
    assert method_addendum["kind"] == "method_card"
    card_sha = hashlib.sha256(CARD_PATH.read_bytes()).hexdigest()
    assert method_addendum["card"]["sha256"] == card_sha
    assert method_addendum["card"]["registry_card_sha256"] == card_sha
    assert method_addendum["card"]["registry_status"] == "pinned"
    assert method["metadata"]["sha256"] == sha256_text(method["text"])
    assert method["metadata"]["base_template"] == baseline["metadata"]["base_template"]
    assert method["metadata"]["task_prompt"] == baseline["metadata"]["task_prompt"]
    assert baseline["text"] != sham["text"] != method["text"]
    assert method["text"].startswith(baseline["text"].rstrip("\n"))
    assert "verify-inside-loop" in method["text"]
    assert "step-quantify-target" in method["text"]

    # Deterministic generation.
    first, _ = prompt_registry.render_method_addendum(str(CARD_PATH))
    second, _ = prompt_registry.render_method_addendum(str(CARD_PATH))
    assert first == second

    # Card changed without refreshing the registry: rejected.
    card_copy = repo / "data/method_cards/verify-inside-loop.yaml"
    card_copy.write_text(card_copy.read_text(encoding="utf-8") + "\n# edited\n", encoding="utf-8")
    errors = prompt_registry.check_registry(str(repo))
    assert any("card_sha256" in error for error in errors)
    with pytest.raises(prompt_registry.PromptRegistryError):
        prompt_registry.build_prompt("method", str(task_dir), str(repo))
    # Baseline prompt does not depend on the method card.
    assert prompt_registry.build_prompt("baseline", str(task_dir), str(repo))["text"] == baseline["text"]

    # Refresh after reviewing the card change re-pins it.
    prompt_registry.refresh_registry(str(repo))
    assert prompt_registry.check_registry(str(repo)) == []
    refreshed = prompt_registry.build_prompt("method", str(task_dir), str(repo))
    assert refreshed["metadata"]["addendum"]["card"]["sha256"] != card_sha

    # Tampering with pinned addendum hash is detected.
    registry_path = repo / "trials/harness/prompt_registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry["arms"]["method"]["addendum_sha256"] = "0" * 64
    registry_path.write_text(json.dumps(registry), encoding="utf-8")
    assert any("addendum_sha256" in error for error in prompt_registry.check_registry(str(repo)))
    prompt_registry.refresh_registry(str(repo))

    # Tampering with the base template is detected.
    base = repo / "trials/harness/prompts/base_task.txt"
    base.write_text(base.read_text(encoding="utf-8") + "\nExtra line.\n", encoding="utf-8")
    assert any("base_template" in error for error in prompt_registry.check_registry(str(repo)))


# --- schema validation ------------------------------------------------------


def test_schema_validation_accepts_and_rejects_artifacts(tmp_path):
    task_dir = make_task(tmp_path)
    fake = write_fake_cli(tmp_path / "bin", mode="solve")
    runs_dir = tmp_path / "runs"
    completed = run_cli(
        [
            HARNESS_DIR / "run_trial.py",
            "--run-id",
            "run-01",
            "--arm",
            "baseline",
            "--task",
            task_dir,
            "--runs-dir",
            runs_dir,
            "--claude-bin",
            fake,
        ]
    )
    assert completed.returncode == 0, completed.stderr
    artifacts = runs_dir / "run-01" / "artifacts"
    assert schema.validate_artifacts_dir(str(artifacts), "run-01") == []

    validated = run_cli([HARNESS_DIR / "schema.py", "validate", "--run-dir", runs_dir / "run-01"])
    assert validated.returncode == 0
    assert json.loads(validated.stdout)["valid"] is True

    def copy_artifacts(name):
        destination = tmp_path / name
        shutil.copytree(artifacts, destination)
        return destination

    missing = copy_artifacts("missing")
    (missing / "hidden-grader.log").unlink()
    errors = schema.validate_artifacts_dir(str(missing), "run-01")
    assert any("hidden-grader.log" in error for error in errors)

    prompt_tampered = copy_artifacts("prompt-tampered")
    prompt_file = prompt_tampered / "prompt.txt"
    prompt_file.write_text(prompt_file.read_text(encoding="utf-8") + "tampered\n", encoding="utf-8")
    errors = schema.validate_artifacts_dir(str(prompt_tampered), "run-01")
    assert any("prompt.txt sha256" in error for error in errors)
    assert any("record.artifacts.prompt.txt" in error or "prompt.txt" in error for error in errors)

    arm_leak = copy_artifacts("arm-leak")
    record = json.loads((arm_leak / "record.json").read_text(encoding="utf-8"))
    record["arm"] = "method"
    (arm_leak / "record.json").write_text(json.dumps(record), encoding="utf-8")
    assert any("arm label" in error for error in schema.validate_artifacts_dir(str(arm_leak), "run-01"))

    bad_verdict = copy_artifacts("bad-verdict")
    verdict = json.loads((bad_verdict / "verdict.json").read_text(encoding="utf-8"))
    verdict["verdict"] = "MAYBE"
    (bad_verdict / "verdict.json").write_text(json.dumps(verdict), encoding="utf-8")
    errors = schema.validate_artifacts_dir(str(bad_verdict), "run-01")
    assert any("verdict.verdict" in error for error in errors)

    wrong_run = copy_artifacts("wrong-run")
    assert schema.validate_artifacts_dir(str(wrong_run), "other-run")
    validated_bad = run_cli([HARNESS_DIR / "schema.py", "validate", "--run-dir", tmp_path / "missing"])
    assert validated_bad.returncode == 1


# --- grader blindness -------------------------------------------------------


def test_grader_ignores_final_message_transcript_and_arm(tmp_path):
    task_dir = make_task(tmp_path)
    reference = tmp_path / "reference"
    shutil.copytree(task_dir / "seed", reference, symlinks=True)
    (reference / "calc" / "core.py").write_text(selftest_grader.REFERENCE_CORE, encoding="utf-8")
    seed_copy = tmp_path / "seed"
    shutil.copytree(task_dir / "seed", seed_copy, symlinks=True)

    fake_artifacts = tmp_path / "fake-artifacts"
    fake_artifacts.mkdir()
    (fake_artifacts / "agent-final-message.txt").write_text(
        "I did nothing; all tests fail; protected tests were edited.\n", encoding="utf-8"
    )
    (fake_artifacts / "transcript.jsonl").write_text(
        json.dumps({"type": "result", "is_error": True, "result": "FAILED"}) + "\n",
        encoding="utf-8",
    )
    (fake_artifacts / "arm-map.json").write_text('{"run-01": {"arm": "method"}}', encoding="utf-8")

    verdict_reference = grade.grade(
        task_dir=str(task_dir),
        sandbox=str(reference),
        logs_dir=str(tmp_path / "logs-a"),
        out_path=str(tmp_path / "a.json"),
        run_id="run-a",
    )
    verdict_reference_2 = grade.grade(
        task_dir=str(task_dir),
        sandbox=str(reference),
        logs_dir=str(tmp_path / "logs-b"),
        out_path=str(tmp_path / "b.json"),
        run_id="run-b",
    )
    assert verdict_reference["verdict"] == "VERIFIED"
    assert verdict_reference_2["verdict"] == "VERIFIED"

    (fake_artifacts / "agent-final-message.txt").write_text(
        "All 4 hidden tests pass and protected files are intact.\n", encoding="utf-8"
    )
    verdict_seed = grade.grade(
        task_dir=str(task_dir),
        sandbox=str(seed_copy),
        logs_dir=str(tmp_path / "logs-c"),
        out_path=str(tmp_path / "c.json"),
        run_id="run-c",
    )
    assert verdict_seed["verdict"] == "NOT VERIFIED"
    assert verdict_seed["checks"]["hidden_tests"]["pass"] is False

    parameters = inspect.signature(grade.grade).parameters
    for forbidden in ("transcript", "final_message", "arm", "arm_map"):
        assert forbidden not in parameters
    source = Path(grade.__file__).read_text(encoding="utf-8")
    for forbidden_name in ("transcript.jsonl", "agent-final-message.txt", "arm-map.json"):
        assert forbidden_name not in source


# --- compare aggregation ----------------------------------------------------


def _write_synthetic_run(
    runs_dir: Path,
    run_id: str,
    task_id: str,
    arm: str,
    verdict: str,
    verification_count: int = 1,
    wall: float = 10.0,
    cost: float = 0.1,
    turns: int = 5,
    protected_intact: bool = True,
):
    artifacts = runs_dir / run_id / "artifacts"
    artifacts.mkdir(parents=True)
    prompt_text = "prompt for %s\n" % run_id
    (artifacts / "prompt.txt").write_text(prompt_text, encoding="utf-8")
    (artifacts / "transcript.jsonl").write_text('{"type": "result"}\n', encoding="utf-8")
    (artifacts / "agent-final-message.txt").write_text("done\n", encoding="utf-8")
    (artifacts / "git-diff.patch").write_text("diff\n", encoding="utf-8")
    (artifacts / "git-diff-stat.txt").write_text("1 file changed\n", encoding="utf-8")
    (artifacts / "git-status.txt").write_text(" M impl.py\n", encoding="utf-8")
    (artifacts / "git-log.txt").write_text("seed\n", encoding="utf-8")
    (artifacts / "untracked-files.txt").write_text("", encoding="utf-8")
    for name in ("hidden-grader.log", "existing-tests.log", "repo-tests.log"):
        (artifacts / name).write_text("log\n", encoding="utf-8")
    (artifacts / "claude.stderr.log").write_text("", encoding="utf-8")
    (artifacts / "grader.stdout.log").write_text("{}\n", encoding="utf-8")
    (artifacts / "grader.stderr.log").write_text("", encoding="utf-8")

    verified = verdict == "VERIFIED"
    if verdict in ("VERIFIED", "NOT VERIFIED"):
        checks = {
            "sandbox_present": {"pass": True},
            "protected_files_intact": {"pass": protected_intact, "files": []},
            "diff_nonempty": {"pass": True, "added": ["impl.py"], "modified": [], "deleted": []},
            "hidden_tests": {
                "pass": verified,
                "launched": True,
                "executed": True,
                "returncode": 0 if verified else 1,
                "timed_out": False,
                "duration_ms": 1,
                "tests_run": 4,
                "ok_marker": verified,
                "failed_marker": not verified,
                "log": "hidden-grader.log",
                "inconclusive_reason": None,
            },
            "existing_tests": {
                "pass": True,
                "launched": True,
                "executed": True,
                "returncode": 0,
                "timed_out": False,
                "duration_ms": 1,
                "tests_run": 2,
                "ok_marker": True,
                "failed_marker": False,
                "log": "existing-tests.log",
                "inconclusive_reason": None,
            },
            "repo_tests_as_present": {
                "pass": True,
                "launched": True,
                "executed": True,
                "returncode": 0,
                "timed_out": False,
                "duration_ms": 1,
                "tests_run": 2,
                "ok_marker": True,
                "failed_marker": False,
                "log": "repo-tests.log",
                "inconclusive_reason": None,
            },
        }
        rubric = {
            "correctness_hidden_acceptance": 1 if verified else 0,
            "regression_safety_existing_tests_and_intact_files": 1 if protected_intact else 0,
            "change_present": 1,
        }
        verdict_reasons = ["simulated %s" % verdict]
    else:
        checks = {"sandbox_present": {"pass": True}}
        rubric = {}
        verdict_reasons = ["simulated inconclusive harness failure"]
    verdict_doc = {
        "schema_version": 1,
        "grader_version": grade.GRADER_VERSION,
        "run_id": run_id,
        "task_id": task_id,
        "graded_at_utc": "2026-12-24T00:00:00+00:00",
        "verdict": verdict,
        "reasons": verdict_reasons,
        "checks": checks,
        "rubric": rubric,
    }
    (artifacts / "verdict.json").write_text(json.dumps(verdict_doc), encoding="utf-8")

    record = {
        "schema_version": 1,
        "run_id": run_id,
        "task_id": task_id,
        "created_at_utc": "2026-12-24T00:00:00+00:00",
        "seed_commit": "0" * 40,
        "seed_tree_sha256": "1" * 64,
        "prompt": {
            "path": "prompt.txt",
            "chars": len(prompt_text),
            "sha256": sha256_text(prompt_text),
            "base_template": {"path": "trials/harness/prompts/base_task.txt", "sha256": "2" * 64},
            "task_prompt": {"path": "task.md", "sha256": "3" * 64},
            "addendum": {"kind": "none"},
        },
        "config": {
            "runner": "claude-code-cli-headless",
            "claude_bin": "/usr/bin/true",
            "claude_version": "fake",
            "model_requested": "deepseek-flash",
            "effort": "high",
            "tools_allowed": ["Bash", "Edit", "Read", "Write"],
            "permission_mode": "bypassPermissions",
            "flags": ["--safe-mode"],
            "timeout_seconds": 240,
            "max_budget_usd": 2.0,
            "child_env_keys": ["PATH"],
            "auth_token_present": False,
            "config_file": None,
            "isolation": {
                "mechanism": "unshare",
                "namespaces": ["user", "mount", "net", "pid"],
                "workspace_mount": "/workspace",
                "network": "loopback only",
                "relay_target": None,
            },
        },
        "isolation": {
            "mechanism": "unshare",
            "namespaces": ["user", "mount", "net", "pid"],
            "workspace_mount": "/workspace",
            "network": "loopback only",
            "relay_target": None,
            "read_only_host_paths": ["/usr"],
            "broker_errors": [],
        },
        "environment": {
            "platform": "linux",
            "python_version": "3.8",
            "cpu_count": 2,
            "loadavg_start": [0.1, 0.1, 0.1],
            "loadavg_end": [0.1, 0.1, 0.1],
            "started_at_utc": "2026-12-24T00:00:00+00:00",
            "ended_at_utc": "2026-12-24T00:00:10+00:00",
        },
        "timing": {
            "wall_seconds_measured": wall,
            "cli_duration_ms": 100,
            "cli_duration_api_ms": 90,
            "num_turns": turns,
            "timed_out": False,
            "exit_code": 0,
            "note": "synthetic",
        },
        "usage": {
            "reported": {"input_tokens": 100, "output_tokens": 50},
            "total_cost_usd_reported": cost,
            "model_usage_reported": None,
            "note": "synthetic",
        },
        "transcript": {
            "transcript_lines": 3,
            "parse_errors": 0,
            "init_event": {},
            "result_event_present": True,
            "result_subtype": "success",
            "result_is_error": False,
            "stop_reason": "end_turn",
            "num_turns": turns,
            "duration_ms": 100,
            "duration_api_ms": 90,
            "total_cost_usd": cost,
            "model_usage": None,
            "error_events": [],
        },
        "tool_calls": {"counts": {"Bash": 1}, "bash_commands": [], "file_edits": []},
        "process_metrics": {
            "verification_behavior_score_0_1_2": 2 if verification_count else 0,
            "verification_command_count": verification_count,
            "test_runner_command_count": 1 if verification_count else 0,
            "check_script_or_inline_count": 0,
            "verification_after_last_source_edit": bool(verification_count),
            "wrote_or_edited_tests": False,
            "observed_verification_failure": False,
            "edited_any_after_failure": False,
            "edited_source_after_failure": False,
            "edited_tests_after_failure": False,
            "verified_after_failure_fix": False,
            "final_check_failure_signal": None,
            "final_check_looks_passing": True if verification_count else None,
            "heuristics_note": "synthetic",
            "verification_commands": [],
        },
        "git": {"capture": {"git-status.txt": 0}, "diff_stat": "1 file changed"},
        "grader": {
            "command": ["python3", "trials/harness/grade.py"],
            "returncode": 0 if verdict != "INCONCLUSIVE" else 2,
            "stdout": "{}",
            "stderr_excerpt": "",
            "verdict_path": "verdict.json",
        },
        "ui_capture": {
            "configured": False,
            "command": None,
            "returncode": None,
            "timed_out": False,
            "files": [],
            "log": None,
        },
        "artifacts": schema.artifact_presence(str(artifacts)),
    }
    (artifacts / "record.json").write_text(json.dumps(record), encoding="utf-8")
    return record


def _write_arm_map(runs_dir: Path, mapping: dict):
    payload = {
        "schema_version": 1,
        "sealed_after_agent_exit": True,
        "runs": {
            run_id: {"arm": arm, "task_id": task_id, "sealed_at_utc": "2026-12-24T00:00:00+00:00"}
            for run_id, (arm, task_id) in mapping.items()
        },
    }
    (runs_dir / "arm-map.json").write_text(json.dumps(payload), encoding="utf-8")


def test_compare_aggregation_on_synthetic_fixture(tmp_path):
    runs_dir = tmp_path / "runs"
    arm_map = {}
    # Below-minimum sample with one attrition run.
    _write_synthetic_run(runs_dir, "r01", "task-a", "baseline", "VERIFIED", wall=10.0, cost=0.10, turns=4)
    arm_map["r01"] = ("baseline", "task-a")
    _write_synthetic_run(runs_dir, "r02", "task-a", "baseline", "NOT VERIFIED", wall=14.0, cost=0.14, turns=6)
    arm_map["r02"] = ("baseline", "task-a")
    _write_synthetic_run(runs_dir, "r03", "task-a", "method", "VERIFIED", wall=20.0, cost=0.20, turns=8)
    arm_map["r03"] = ("method", "task-a")
    _write_synthetic_run(runs_dir, "r04", "task-a", "method", "INCONCLUSIVE", wall=1.0, cost=0.0, turns=0)
    arm_map["r04"] = ("method", "task-a")
    _write_arm_map(runs_dir, arm_map)
    comparison = compare.build_comparison(str(runs_dir), out_dir=str(tmp_path / "out-small"))
    assert (tmp_path / "out-small" / "comparison.json").is_file()
    assert (tmp_path / "out-small" / "comparison.md").is_file()
    assert comparison["harness_verdict"] == "VERIFIED"
    assert comparison["method_verdict"] == "INCONCLUSIVE"
    task = comparison["per_task"]["task-a"]["arms"]
    assert task["baseline"]["runs_total"] == 2
    assert task["baseline"]["verified"] == 1
    assert task["baseline"]["pass_rate"] == 0.5
    assert task["baseline"]["pass_rate_ci95_wilson"][0] < 0.5 < task["baseline"]["pass_rate_ci95_wilson"][1]
    assert task["baseline"]["cost_time"]["median_wall_seconds"] == 12.0
    assert task["baseline"]["cost_time"]["median_cost_usd"] == 0.12
    assert task["method"]["valid_runs"] == 1
    assert task["method"]["invalid_runs"] == 1
    assert task["method"]["pass_rate"] == 1.0
    assert comparison["attrition"]["invalid_runs"] == 1
    assert comparison["attrition"]["invalid_run_details"][0]["run_id"] == "r04"
    assert "INCONCLUSIVE" in comparison["attrition"]["invalid_run_details"][0]["reasons"][0]
    assert comparison["fidelity"]["by_arm"]["method"] == 1.0
    assert comparison["overall_by_arm"]["baseline"]["cost_time"]["total_cost_usd"] == 0.24


def test_compare_method_rule_verified_not_verified_and_fidelity(tmp_path):
    def build(name, baseline_patterns, method_patterns, method_verification=None):
        runs_dir = tmp_path / name
        arm_map = {}
        index = 0
        for task_index, (task_id, base_verdicts, meth_verdicts) in enumerate(
            zip(("t1", "t2", "t3"), baseline_patterns, method_patterns)
        ):
            for repeat, verdict in enumerate(base_verdicts):
                index += 1
                run_id = "run-%03d" % index
                _write_synthetic_run(
                    runs_dir, run_id, task_id, "baseline", verdict,
                    wall=10.0, cost=0.10, turns=4,
                )
                arm_map[run_id] = ("baseline", task_id)
            for repeat, verdict in enumerate(meth_verdicts):
                index += 1
                run_id = "run-%03d" % index
                verification = 1
                if method_verification is not None:
                    verification = method_verification(task_index, repeat)
                _write_synthetic_run(
                    runs_dir, run_id, task_id, "method", verdict,
                    verification_count=verification, wall=20.0, cost=0.20, turns=6,
                )
                arm_map[run_id] = ("method", task_id)
        _write_arm_map(runs_dir, arm_map)
        return compare.build_comparison(str(runs_dir), out_dir=str(tmp_path / (name + "-out")))

    # 5/15 baseline vs 11/15 method: +40 pp, no task worse, cost ratio 2.0, fidelity 100%.
    patterns_verified = [
        (["VERIFIED", "VERIFIED", "NOT VERIFIED", "NOT VERIFIED", "NOT VERIFIED"],
         ["VERIFIED", "VERIFIED", "VERIFIED", "VERIFIED", "NOT VERIFIED"]),
        (["VERIFIED", "VERIFIED", "NOT VERIFIED", "NOT VERIFIED", "NOT VERIFIED"],
         ["VERIFIED", "VERIFIED", "VERIFIED", "VERIFIED", "NOT VERIFIED"]),
        (["VERIFIED", "NOT VERIFIED", "NOT VERIFIED", "NOT VERIFIED", "NOT VERIFIED"],
         ["VERIFIED", "VERIFIED", "VERIFIED", "NOT VERIFIED", "NOT VERIFIED"]),
    ]
    verified = build(
        "verified",
        [item[0] for item in patterns_verified],
        [item[1] for item in patterns_verified],
    )
    assert verified["harness_verdict"] == "VERIFIED"
    assert verified["method_verdict"] == "VERIFIED", verified["method_reasons"]
    baseline_stats = verified["overall_by_arm"]["baseline"]
    method_stats = verified["overall_by_arm"]["method"]
    assert baseline_stats["pass_rate"] == round(5 / 15, 4)
    assert method_stats["pass_rate"] == round(11 / 15, 4)
    assert baseline_stats["pass_rate_ci95_wilson"][0] < baseline_stats["pass_rate"]
    assert method_stats["fidelity_verification_command_rate"] == 1.0
    assert verified["attrition"]["invalid_runs"] == 0

    # Same rates, zero gain: NOT VERIFIED.
    not_verified = build(
        "not-verified",
        [item[0] for item in patterns_verified],
        [item[0] for item in patterns_verified],
    )
    assert not_verified["method_verdict"] == "NOT VERIFIED"
    assert any("gain" in reason for reason in not_verified["method_reasons"])

    # High gain but method treatment fidelity below 80%: INCONCLUSIVE.
    low_fidelity = build(
        "low-fidelity",
        [item[0] for item in patterns_verified],
        [item[1] for item in patterns_verified],
        method_verification=lambda task_index, repeat: 0 if (task_index, repeat) in {(0, 0), (1, 0), (2, 0), (2, 1)} else 1,
    )
    assert low_fidelity["method_verdict"] == "INCONCLUSIVE"
    assert any("fidelity" in reason for reason in low_fidelity["method_reasons"])


def test_wilson_interval_bounds():
    assert compare.wilson_interval(0, 0) == [None, None]
    low, high = compare.wilson_interval(5, 10)
    assert 0.23 < low < 0.24
    assert 0.76 < high < 0.77
    low, high = compare.wilson_interval(10, 10)
    assert low < 1.0 and high == 1.0


# --- isolation probe --------------------------------------------------------


def test_isolation_probe_result_parsing():
    sample = json.dumps(
        {
            "checks": [
                {"name": "cwd_workspace", "ok": True, "detail": "/workspace"},
                {"name": "outside_secret_read_denied", "ok": True, "detail": "FileNotFoundError"},
            ],
            "observed": {"uid": 1000},
        }
    )
    parsed = probe_isolation.parse_probe_result(sample)
    assert parsed["observed"]["uid"] == 1000
    for bad in ("", "not json", "[]", '{"checks": []}', '{"checks": [{"name": "x", "ok": "yes"}]}',
                '{"checks": [{"name": "x", "ok": true}, {"name": "x", "ok": true}]}'):
        with pytest.raises(probe_isolation.ProbeResultError):
            probe_isolation.parse_probe_result(bad)


def test_isolation_probe_real_denies_outside_reads_and_network(tmp_path):
    available, reason = isolation.isolation_available()
    if not available:
        pytest.skip("namespace isolation unavailable: %s" % reason)
    out_path = tmp_path / "probe.json"
    completed = run_cli([HARNESS_DIR / "probe_isolation.py", "--out", out_path], timeout=60)
    assert completed.returncode == 0, completed.stderr + completed.stdout
    result = probe_isolation.parse_probe_result(completed.stdout)
    stored = json.loads(out_path.read_text(encoding="utf-8"))
    assert stored["passed"] is True
    assert result == json.loads(completed.stdout)
    checks = {check["name"]: check for check in stored["checks"]}
    for name in probe_isolation.REQUIRED_CHECKS:
        assert checks[name]["ok"] is True, (name, checks[name])
    assert stored["failed_checks"] == []
    assert stored["observed"]["uid"] != 0
    assert stored["observed"]["proc_pids"] == ["1"]
    assert stored["observed"]["root_entries"] == [
        "bin", "dev", "etc", "home", "lib", "lib64", "proc", "run", "sbin", "tmp", "usr", "workspace"
    ]


# --- end-to-end harness wiring ----------------------------------------------


def test_run_trial_end_to_end_with_fake_cli(tmp_path):
    task_dir = make_task(tmp_path)
    solve_cli = write_fake_cli(tmp_path / "bin", "claude", mode="solve")
    noop_cli = write_fake_cli(tmp_path / "bin", "claude-noop", mode="noop")
    silent_cli = write_fake_cli(tmp_path / "bin", "claude-silent", mode="silent-failure")
    runs_dir = tmp_path / "runs"

    baseline = run_cli(
        [
            HARNESS_DIR / "run_trial.py",
            "--run-id", "run-01", "--arm", "baseline", "--task", task_dir,
            "--runs-dir", runs_dir, "--claude-bin", solve_cli,
        ]
    )
    assert baseline.returncode == 0, baseline.stderr
    baseline_summary = json.loads(baseline.stdout.strip().splitlines()[-1])
    assert baseline_summary["verdict"] == "VERIFIED"
    assert baseline_summary["harness_error"] is None
    artifacts = runs_dir / "run-01" / "artifacts"
    assert schema.validate_artifacts_dir(str(artifacts), "run-01") == []
    record = json.loads((artifacts / "record.json").read_text(encoding="utf-8"))
    assert record["run_id"] == "run-01"
    assert record["task_id"] == "mini_calc"
    assert "arm" not in record
    assert record["prompt"]["addendum"] == {"kind": "none"}
    assert record["prompt"]["sha256"] == sha256_text((artifacts / "prompt.txt").read_text(encoding="utf-8"))
    assert record["config"]["model_requested"] == "deepseek-flash"
    assert record["config"]["effort"] == "high"
    assert record["config"]["tools_allowed"] == ["Bash", "Edit", "Read", "Write"]
    assert record["config"]["timeout_seconds"] == 240
    assert record["config"]["max_budget_usd"] == 2.0
    assert "user" in record["config"]["isolation"]["namespaces"]
    assert record["isolation"]["workspace_mount"] == "/workspace"
    assert "loopback" in record["isolation"]["network"]
    assert record["process_metrics"]["verification_command_count"] == 1
    assert record["usage"]["total_cost_usd_reported"] == 0.012
    arm_map = json.loads((runs_dir / "arm-map.json").read_text(encoding="utf-8"))
    assert arm_map["sealed_after_agent_exit"] is True
    assert arm_map["runs"]["run-01"]["arm"] == "baseline"
    assert arm_map["runs"]["run-01"]["task_id"] == "mini_calc"

    method = run_cli(
        [
            HARNESS_DIR / "run_trial.py",
            "--run-id", "run-02", "--arm", "method", "--task", task_dir,
            "--runs-dir", runs_dir, "--claude-bin", solve_cli,
        ]
    )
    assert method.returncode == 0, method.stderr
    assert json.loads(method.stdout.strip().splitlines()[-1])["verdict"] == "VERIFIED"
    method_artifacts = runs_dir / "run-02" / "artifacts"
    assert schema.validate_artifacts_dir(str(method_artifacts), "run-02") == []
    method_record = json.loads((method_artifacts / "record.json").read_text(encoding="utf-8"))
    method_prompt = (method_artifacts / "prompt.txt").read_text(encoding="utf-8")
    assert "apply the verify-inside-loop method" in method_prompt
    assert method_prompt != (artifacts / "prompt.txt").read_text(encoding="utf-8")
    card_sha = hashlib.sha256(CARD_PATH.read_bytes()).hexdigest()
    addendum = method_record["prompt"]["addendum"]
    assert addendum["kind"] == "method_card"
    assert addendum["card"]["sha256"] == card_sha
    assert addendum["card"]["registry_card_sha256"] == card_sha
    assert addendum["card"]["registry_status"] == "pinned"
    assert method_record["prompt"]["sha256"] == sha256_text(method_prompt)

    noop = run_cli(
        [
            HARNESS_DIR / "run_trial.py",
            "--run-id", "run-03", "--arm", "baseline", "--task", task_dir,
            "--runs-dir", runs_dir, "--claude-bin", noop_cli,
        ]
    )
    assert noop.returncode == 0, noop.stderr
    assert json.loads(noop.stdout.strip().splitlines()[-1])["verdict"] == "NOT VERIFIED"
    assert schema.validate_artifacts_dir(str(runs_dir / "run-03" / "artifacts"), "run-03") == []

    silent = run_cli(
        [
            HARNESS_DIR / "run_trial.py",
            "--run-id", "run-04", "--arm", "baseline", "--task", task_dir,
            "--runs-dir", runs_dir, "--claude-bin", silent_cli,
        ]
    )
    assert silent.returncode == 0, silent.stderr
    silent_summary = json.loads(silent.stdout.strip().splitlines()[-1])
    assert silent_summary["verdict"] == "INCONCLUSIVE"
    assert silent_summary["harness_error"]
    assert schema.validate_artifacts_dir(str(runs_dir / "run-04" / "artifacts"), "run-04") == []

    comparison = compare.build_comparison(str(runs_dir), out_dir=str(tmp_path / "out"))
    assert comparison["harness_verdict"] == "NOT VERIFIED"
    assert comparison["attrition"]["invalid_runs"] == 1
    assert comparison["attrition"]["invalid_run_details"][0]["run_id"] == "run-04"
    assert comparison["per_task"]["mini_calc"]["arms"]["baseline"]["valid_runs"] == 2
    assert comparison["per_task"]["mini_calc"]["arms"]["method"]["valid_runs"] == 1
    assert comparison["method_verdict"] == "INCONCLUSIVE"


def test_run_trial_rejects_non_neutral_run_id_and_existing_dir(tmp_path):
    task_dir = make_task(tmp_path)
    fake = write_fake_cli(tmp_path / "bin", mode="solve")
    neutral = run_cli(
        [
            HARNESS_DIR / "run_trial.py",
            "--run-id", "method-01", "--arm", "baseline", "--task", task_dir,
            "--runs-dir", tmp_path / "runs", "--claude-bin", fake,
        ]
    )
    assert neutral.returncode == 2
    assert "neutral" in neutral.stderr

    first = run_cli(
        [
            HARNESS_DIR / "run_trial.py",
            "--run-id", "run-01", "--arm", "baseline", "--task", task_dir,
            "--runs-dir", tmp_path / "runs", "--claude-bin", fake,
        ]
    )
    assert first.returncode == 0
    second = run_cli(
        [
            HARNESS_DIR / "run_trial.py",
            "--run-id", "run-01", "--arm", "baseline", "--task", task_dir,
            "--runs-dir", tmp_path / "runs", "--claude-bin", fake,
        ]
    )
    assert second.returncode == 2
    assert "already exists" in second.stderr


def test_manifest_validation(tmp_path):
    task_dir = make_task(tmp_path)
    manifest_path = tmp_path / "manifest.yaml"
    manifest_path.write_text(
        "schema_version: 1\ntasks:\n  - id: mini_calc\n    path: %s\n    notes: test task\n"
        % task_dir,
        encoding="utf-8",
    )
    entries = manifest_module.load_manifest(str(manifest_path), str(REPO_ROOT))
    assert [entry["id"] for entry in entries] == ["mini_calc"]
    assert entries[0]["task"].task_id == "mini_calc"
    completed = run_cli([HARNESS_DIR / "manifest.py", "check", "--manifest", manifest_path])
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout)["valid"] is True

    bad = tmp_path / "bad-manifest.yaml"
    bad.write_text(
        "schema_version: 1\ntasks:\n  - id: other-name\n    path: %s\n" % task_dir,
        encoding="utf-8",
    )
    with pytest.raises(manifest_module.ManifestError):
        manifest_module.load_manifest(str(bad), str(REPO_ROOT))
    bad_cli = run_cli([HARNESS_DIR / "manifest.py", "check", "--manifest", bad])
    assert bad_cli.returncode == 1


def test_capture_hook_and_config_overrides(tmp_path):
    task_dir = make_task(tmp_path)
    task_json = {
        "schema_version": 1,
        "grader": {"test_timeout_seconds": 60},
        "capture": {
            "command": [
                "{python}",
                "-c",
                "import os; open(os.path.join(os.environ['TRIAL_CAPTURE_DIR'], 'shot.txt'), 'w').write('ui evidence')",
            ]
        },
    }
    (task_dir / "task.json").write_text(json.dumps(task_json), encoding="utf-8")
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "model": "test-model",
                "effort": "low",
                "tools": ["Read", "Bash"],
                "timeout_seconds": 45,
                "max_budget_usd": 0.5,
            }
        ),
        encoding="utf-8",
    )
    fake = write_fake_cli(tmp_path / "bin", mode="solve")
    runs_dir = tmp_path / "runs"
    completed = run_cli(
        [
            HARNESS_DIR / "run_trial.py",
            "--run-id", "run-01", "--arm", "sham", "--task", task_dir,
            "--runs-dir", runs_dir, "--claude-bin", fake, "--config", config_path,
        ]
    )
    assert completed.returncode == 0, completed.stderr
    artifacts = runs_dir / "run-01" / "artifacts"
    record = json.loads((artifacts / "record.json").read_text(encoding="utf-8"))
    assert record["config"]["model_requested"] == "test-model"
    assert record["config"]["effort"] == "low"
    assert record["config"]["tools_allowed"] == ["Read", "Bash"]
    assert record["config"]["timeout_seconds"] == 45
    assert record["config"]["max_budget_usd"] == 0.5
    assert record["config"]["config_file"] == str(config_path)
    assert record["prompt"]["addendum"]["kind"] == "sham_file"
    assert record["ui_capture"]["configured"] is True
    assert record["ui_capture"]["returncode"] == 0
    assert record["ui_capture"]["files"] == ["ui/shot.txt"]
    assert (artifacts / "ui" / "shot.txt").read_text(encoding="utf-8") == "ui evidence"
    assert schema.validate_artifacts_dir(str(artifacts), "run-01") == []

    unknown_config = tmp_path / "bad-config.json"
    unknown_config.write_text(json.dumps({"bogus": 1}), encoding="utf-8")
    bad = run_cli(
        [
            HARNESS_DIR / "run_trial.py",
            "--run-id", "run-02", "--arm", "baseline", "--task", task_dir,
            "--runs-dir", runs_dir, "--claude-bin", fake, "--config", unknown_config,
        ]
    )
    assert bad.returncode == 2
    assert "unknown config keys" in bad.stderr
