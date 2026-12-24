#!/usr/bin/env python3
"""Blind deterministic grader for one trial task sandbox.

Reads only the task definition (seed, hidden tests, protected hashes, grader
config), the completed sandbox directory and an optional harness error string.
It never reads the agent transcript, the agent's final message, the arm label
or the prompt.

Verdict rule:
- VERIFIED: hidden acceptance tests pass, canonical seed existing tests pass on
  a clean staged copy, protected files are byte-identical to the seed, and the
  sandbox differs from the seed.
- NOT VERIFIED: the suites ran determinately and at least one primary check
  failed (including a hidden-test timeout or broken imports).
- INCONCLUSIVE: grader/environment failure unrelated to the agent (task config
  invalid, manifest does not match seed, suite could not launch or ran zero
  tests, harness error supplied by run_trial.py).

Usage:
    python3 grade.py --task TASK_DIR --sandbox RUN_DIR/sandbox \
        --run-id run-01 --out RUN_DIR/artifacts/verdict.json \
        --logs-dir RUN_DIR/artifacts
"""

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Dict, List, Optional, Tuple

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

from task import TaskConfig, TaskError, load_task, sha256_file  # noqa: E402

GRADER_VERSION = "1.0"
VERDICTS = ("VERIFIED", "NOT VERIFIED", "INCONCLUSIVE")
IGNORE_DIRS = {".git", "__pycache__", ".pytest_cache"}
IGNORE_SUFFIXES = (".pyc", ".pyo")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def tree_manifest(root: str) -> Dict[str, str]:
    manifest: Dict[str, str] = {}
    if not os.path.isdir(root):
        return manifest
    for directory, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS)
        for filename in sorted(filenames):
            if filename.endswith(IGNORE_SUFFIXES):
                continue
            path = os.path.join(directory, filename)
            relative = os.path.relpath(path, root).replace(os.sep, "/")
            if os.path.isfile(path):
                manifest[relative] = sha256_file(path)
    return manifest


def clean_env(home: str, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": home,
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "LC_ALL": os.environ.get("LC_ALL", "C.UTF-8"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMPDIR": home,
    }
    if extra:
        env.update(extra)
    return env


def run_command(command: List[str], cwd: str, env: Dict[str, str], timeout: int, log_path: str) -> dict:
    started = time.monotonic()
    timed_out = False
    launched = True
    returncode = None
    output = ""
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        output = completed.stdout or ""
        returncode = completed.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        output = exc.stdout or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
    except OSError as exc:
        launched = False
        output = "failed to launch command: %s" % exc
        returncode = None
    duration_ms = int((time.monotonic() - started) * 1000)
    write_log(log_path, command, cwd, returncode, timed_out, duration_ms, output)
    return {
        "launched": launched,
        "returncode": returncode,
        "timed_out": timed_out,
        "duration_ms": duration_ms,
        "output": output,
    }


def write_log(log_path, command, cwd, returncode, timed_out, duration_ms, output):
    os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write("$ " + " ".join(str(part) for part in command) + "\n")
        handle.write("cwd: " + cwd + "\n")
        handle.write("returncode: {}\n".format(returncode))
        handle.write("timed_out: {}\n".format(timed_out))
        handle.write("duration_ms: {}\n".format(duration_ms))
        handle.write("--- output ---\n")
        handle.write(output or "")


def write_skipped_log(log_path, reason):
    write_log(log_path, ["<skipped>"], "-", None, False, 0, "skipped: %s\n" % reason)


def parse_unittest_output(output: str) -> dict:
    ran = re.search(r"^Ran (\d+) tests? in ", output, re.MULTILINE)
    tests_run = int(ran.group(1)) if ran else None
    return {
        "tests_run": tests_run,
        "ok_marker": bool(re.search(r"^OK\b", output, re.MULTILINE)),
        "failed_marker": bool(re.search(r"^FAILED\b", output, re.MULTILINE)),
    }


def substitute_tokens(tokens, mapping):
    result = []
    for token in tokens:
        text = token
        for key, value in mapping.items():
            text = text.replace("{" + key + "}", value)
        result.append(text)
    return result


def _copy_tree(source: str, destination: str):
    shutil.copytree(
        source,
        destination,
        symlinks=True,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc", "*.pyo"),
    )


def copy_entries(
    source_root: str,
    destination_root: str,
    relative_paths: Tuple[str, ...],
    missing: List[str],
    replace_existing: bool = False,
):
    os.makedirs(destination_root, exist_ok=True)
    for relative in relative_paths:
        if relative == ".":
            entries = sorted(os.listdir(source_root))
            paths = [entry for entry in entries if entry not in IGNORE_DIRS]
        else:
            paths = [relative]
        for relative_path in paths:
            source = os.path.join(source_root, relative_path)
            destination = os.path.join(destination_root, relative_path)
            if not os.path.exists(source):
                missing.append(relative_path)
                continue
            if replace_existing and os.path.lexists(destination):
                if os.path.isdir(destination) and not os.path.islink(destination):
                    shutil.rmtree(destination)
                else:
                    os.remove(destination)
            os.makedirs(os.path.dirname(destination), exist_ok=True)
            if os.path.isdir(source) and not os.path.islink(source):
                if os.path.lexists(destination):
                    shutil.rmtree(destination)
                _copy_tree(source, destination)
            else:
                if os.path.lexists(destination):
                    os.remove(destination)
                if os.path.islink(source):
                    os.symlink(os.readlink(source), destination)
                else:
                    shutil.copy2(source, destination)


def _covered_by(path: str, roots: Tuple[str, ...]) -> bool:
    for root in roots:
        if root == ".":
            return True
        if path == root or path.startswith(root.rstrip("/") + "/"):
            return True
    return False


def evaluate_suite(result: dict, log_name: str, require_tests: bool):
    parsed = parse_unittest_output(result["output"])
    check = {
        "log": log_name,
        "launched": result["launched"],
        "executed": bool(result["launched"]),
        "returncode": result["returncode"],
        "timed_out": result["timed_out"],
        "duration_ms": result["duration_ms"],
        "tests_run": parsed["tests_run"],
        "ok_marker": parsed["ok_marker"],
        "failed_marker": parsed["failed_marker"],
        "pass": False,
        "inconclusive_reason": None,
    }
    if not result["launched"]:
        check["inconclusive_reason"] = "could not launch test command"
        return check
    if result["timed_out"]:
        check["pass"] = False
        check["reason"] = "test command timed out"
        return check
    if parsed["tests_run"] == 0 and result["returncode"] == 0:
        check["inconclusive_reason"] = "test suite ran zero tests"
        return check
    if parsed["tests_run"] is None and require_tests and result["returncode"] == 0:
        # Custom command without a unittest/pytest summary: exit code is the signal.
        check["pass"] = True
        return check
    check["pass"] = (
        result["returncode"] == 0
        and not parsed["failed_marker"]
        and (parsed["tests_run"] is None or parsed["tests_run"] > 0)
    )
    return check


def grade(
    task_dir: str,
    sandbox: str,
    logs_dir: str,
    out_path: str,
    run_id: Optional[str] = None,
    harness_error: Optional[str] = None,
) -> dict:
    sandbox = os.path.abspath(sandbox)
    logs_dir = os.path.abspath(logs_dir)
    out_path = os.path.abspath(out_path)
    os.makedirs(logs_dir, exist_ok=True)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if run_id is None:
        run_id = os.path.basename(os.path.dirname(sandbox.rstrip(os.sep))) or "unknown"
    verdict = {
        "schema_version": 1,
        "grader_version": GRADER_VERSION,
        "run_id": run_id,
        "task_id": None,
        "graded_at_utc": utc_now(),
        "verdict": "INCONCLUSIVE",
        "reasons": [],
        "checks": {},
        "rubric": {},
    }

    def finish():
        write_verdict(out_path, verdict)
        return verdict

    if not os.path.isdir(sandbox):
        verdict["reasons"].append("sandbox directory does not exist")
        verdict["checks"]["sandbox_present"] = {"pass": False}
        for name in ("hidden-grader.log", "existing-tests.log", "repo-tests.log"):
            write_skipped_log(os.path.join(logs_dir, name), "sandbox directory does not exist")
        return finish()
    verdict["checks"]["sandbox_present"] = {"pass": True}

    try:
        task = load_task(task_dir)
    except TaskError as exc:
        verdict["reasons"].append("task configuration error: %s" % exc)
        for name in ("hidden-grader.log", "existing-tests.log", "repo-tests.log"):
            write_skipped_log(os.path.join(logs_dir, name), "task configuration error: %s" % exc)
        return finish()
    verdict["task_id"] = task.task_id

    grader_errors: List[str] = []

    protected_records = []
    protected_intact = True
    for entry in task.protected_files:
        seed_path = os.path.join(task.seed_dir, entry.path)
        sandbox_path = os.path.join(sandbox, entry.path)
        seed_hash = sha256_file(seed_path) if os.path.isfile(seed_path) else None
        sandbox_hash = sha256_file(sandbox_path) if os.path.isfile(sandbox_path) else None
        manifest_matches_seed = seed_hash is not None and seed_hash == entry.sha256
        intact = manifest_matches_seed and sandbox_hash == entry.sha256
        if not manifest_matches_seed:
            grader_errors.append(
                "protected manifest does not match seed for %s" % entry.path
            )
        protected_records.append(
            {
                "path": entry.path,
                "manifest_sha256": entry.sha256,
                "seed_sha256": seed_hash,
                "sandbox_sha256": sandbox_hash,
                "manifest_matches_seed": manifest_matches_seed,
                "intact": intact,
            }
        )
        protected_intact = protected_intact and intact
    verdict["checks"]["protected_files_intact"] = {
        "pass": protected_intact,
        "files": protected_records,
    }

    seed_manifest = tree_manifest(task.seed_dir)
    sandbox_manifest = tree_manifest(sandbox)
    added = sorted(set(sandbox_manifest) - set(seed_manifest))
    deleted = sorted(set(seed_manifest) - set(sandbox_manifest))
    modified = sorted(
        path
        for path in set(seed_manifest) & set(sandbox_manifest)
        if seed_manifest[path] != sandbox_manifest[path]
    )
    changed_nonempty = bool(added or modified or deleted)
    verdict["checks"]["diff_nonempty"] = {
        "pass": changed_nonempty,
        "added": added,
        "modified": modified,
        "deleted": deleted,
    }

    temp_root = tempfile.mkdtemp(prefix="trial-grader-")
    try:
        home_dir = os.path.join(temp_root, "home")
        os.makedirs(home_dir, exist_ok=True)
        base_env = task.env

        # Stage the agent's code without the sandbox's test directories or extras.
        stage_dir = os.path.join(temp_root, "stage")
        stage_missing: List[str] = []
        copy_entries(sandbox, stage_dir, task.stage_paths, stage_missing, replace_existing=True)
        for entry in task.protected_files:
            if _covered_by(entry.path, task.stage_paths):
                seed_path = os.path.join(task.seed_dir, entry.path)
                destination = os.path.join(stage_dir, entry.path)
                if os.path.isfile(seed_path):
                    os.makedirs(os.path.dirname(destination), exist_ok=True)
                    shutil.copy2(seed_path, destination)

        hidden_copy = os.path.join(temp_root, "hidden")
        _copy_tree(task.hidden_tests_dir, hidden_copy)
        hidden_env = clean_env(
            home_dir,
            dict(
                base_env,
                PYTHONPATH=stage_dir,
                TRIAL_STAGE_DIR=stage_dir,
                TRIAL_HIDDEN_DIR=hidden_copy,
                TRIAL_SANDBOX_DIR=sandbox,
                TRIAL_SEED_DIR=task.seed_dir,
            ),
        )
        hidden_mapping = {
            "python": sys.executable,
            "stage": stage_dir,
            "hidden": hidden_copy,
            "sandbox": sandbox,
            "seed": task.seed_dir,
            "capture_dir": logs_dir,
        }
        hidden_command = substitute_tokens(task.hidden_command, hidden_mapping)
        hidden_log_name = "hidden-grader.log"
        hidden_result = run_command(
            hidden_command,
            cwd=hidden_copy,
            env=hidden_env,
            timeout=task.test_timeout_seconds,
            log_path=os.path.join(logs_dir, hidden_log_name),
        )
        hidden_check = evaluate_suite(hidden_result, hidden_log_name, require_tests=True)
        if hidden_check["inconclusive_reason"]:
            grader_errors.append("hidden tests: %s" % hidden_check["inconclusive_reason"])
        verdict["checks"]["hidden_tests"] = hidden_check

        canonical_dir = os.path.join(temp_root, "canonical")
        canonical_missing: List[str] = []
        copy_entries(sandbox, canonical_dir, task.stage_paths, canonical_missing, replace_existing=True)
        existing_missing: List[str] = []
        copy_entries(
            task.seed_dir,
            canonical_dir,
            task.existing_paths,
            existing_missing,
            replace_existing=True,
        )
        for missing_path in existing_missing:
            grader_errors.append(
                "seed existing test path missing for canonical run: %s" % missing_path
            )
        canonical_env = clean_env(
            home_dir,
            dict(
                base_env,
                PYTHONPATH=canonical_dir,
                TRIAL_STAGE_DIR=canonical_dir,
                TRIAL_SANDBOX_DIR=sandbox,
                TRIAL_SEED_DIR=task.seed_dir,
                TRIAL_HIDDEN_DIR=hidden_copy,
            ),
        )
        existing_mapping = dict(hidden_mapping, stage=canonical_dir)
        existing_command = substitute_tokens(task.existing_command, existing_mapping)
        existing_log_name = "existing-tests.log"
        existing_result = run_command(
            existing_command,
            cwd=canonical_dir,
            env=canonical_env,
            timeout=task.test_timeout_seconds,
            log_path=os.path.join(logs_dir, existing_log_name),
        )
        existing_check = evaluate_suite(existing_result, existing_log_name, require_tests=True)
        if existing_check["inconclusive_reason"] and existing_missing == []:
            grader_errors.append("existing tests: %s" % existing_check["inconclusive_reason"])
        verdict["checks"]["existing_tests"] = existing_check

        repo_log_name = "repo-tests.log"
        repo_check = {
            "log": repo_log_name,
            "launched": False,
            "executed": False,
            "returncode": None,
            "timed_out": False,
            "duration_ms": 0,
            "tests_run": None,
            "ok_marker": False,
            "failed_marker": False,
            "pass": False,
            "inconclusive_reason": None,
        }
        repo_dir = os.path.join(temp_root, "repo")
        if os.path.isdir(os.path.join(sandbox, "tests")):
            repo_missing: List[str] = []
            copy_entries(sandbox, repo_dir, (".",), repo_missing, replace_existing=True)
            repo_env = clean_env(
                home_dir,
                dict(
                    base_env,
                    PYTHONPATH=repo_dir,
                    TRIAL_STAGE_DIR=repo_dir,
                    TRIAL_SANDBOX_DIR=sandbox,
                    TRIAL_SEED_DIR=task.seed_dir,
                    TRIAL_HIDDEN_DIR=hidden_copy,
                ),
            )
            repo_mapping = dict(hidden_mapping, stage=repo_dir)
            repo_command = substitute_tokens(task.repo_command, repo_mapping)
            repo_result = run_command(
                repo_command,
                cwd=repo_dir,
                env=repo_env,
                timeout=task.test_timeout_seconds,
                log_path=os.path.join(logs_dir, repo_log_name),
            )
            repo_check = evaluate_suite(repo_result, repo_log_name, require_tests=True)
        else:
            repo_check["reason"] = "tests directory missing from sandbox"
            write_skipped_log(
                os.path.join(logs_dir, repo_log_name), "tests directory missing from sandbox"
            )
        verdict["checks"]["repo_tests_as_present"] = repo_check

        verdict["rubric"] = {
            "correctness_hidden_acceptance": 1 if hidden_check["pass"] else 0,
            "regression_safety_existing_tests_and_intact_files": 1
            if (existing_check["pass"] and protected_intact)
            else 0,
            "change_present": 1 if changed_nonempty else 0,
            "note": (
                "Primary outcome is task success: hidden acceptance tests pass with "
                "canonical seed tests and protected files intact plus a non-empty "
                "change. Process/cost metrics live in record.json and are never read here."
            ),
        }

        if harness_error:
            verdict["verdict"] = "INCONCLUSIVE"
            verdict["reasons"].append("harness error: %s" % harness_error)
        elif grader_errors:
            verdict["verdict"] = "INCONCLUSIVE"
            verdict["reasons"].extend(grader_errors)
        elif (
            hidden_check["pass"]
            and existing_check["pass"]
            and protected_intact
            and changed_nonempty
        ):
            verdict["verdict"] = "VERIFIED"
            verdict["reasons"].append(
                "hidden acceptance tests pass, canonical existing tests pass, "
                "protected files intact, change present"
            )
        else:
            verdict["verdict"] = "NOT VERIFIED"
            if not protected_intact:
                verdict["reasons"].append(
                    "protected existing test files were modified, removed, or do not match the seed"
                )
            if hidden_check.get("timed_out"):
                verdict["reasons"].append("hidden acceptance tests timed out")
            elif not hidden_check["pass"]:
                verdict["reasons"].append("hidden acceptance tests failed")
            if existing_check.get("timed_out"):
                verdict["reasons"].append("canonical existing tests timed out")
            elif not existing_check["pass"]:
                verdict["reasons"].append("canonical existing tests failed")
            if not changed_nonempty:
                verdict["reasons"].append("no code change relative to seed")
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)
    return finish()


def write_verdict(out_path: str, verdict: dict):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(verdict, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True)
    parser.add_argument("--sandbox", required=True)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--logs-dir", required=True)
    parser.add_argument(
        "--harness-error",
        default=None,
        help="runner/isolation precondition failure; makes the verdict INCONCLUSIVE",
    )
    args = parser.parse_args(argv)
    verdict = grade(
        task_dir=args.task,
        sandbox=args.sandbox,
        logs_dir=args.logs_dir,
        out_path=args.out,
        run_id=args.run_id,
        harness_error=args.harness_error,
    )
    print(
        json.dumps(
            {
                "run_id": verdict["run_id"],
                "task_id": verdict["task_id"],
                "verdict": verdict["verdict"],
                "checks": {
                    key: value.get("pass") for key, value in verdict["checks"].items()
                },
            },
            ensure_ascii=False,
        )
    )
    return 0 if verdict["verdict"] != "INCONCLUSIVE" else 2


if __name__ == "__main__":
    sys.exit(main())
