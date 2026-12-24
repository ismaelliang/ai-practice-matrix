#!/usr/bin/env python3
"""Three-state grader self-test for trial tasks (seed / reference / tampered).

Copies each task seed to a temporary sandbox, overlays the task's `reference/`
directory for the reference state, and appends garbage to the first protected
file for the tampered state. Runs the real blind grader (`grade.py`) and asserts:

    seed      -> NOT VERIFIED
    reference -> VERIFIED
    tampered  -> NOT VERIFIED

Usage:
    python3 trials/calibration/selftest_tasks.py [--task-id ID ...] [--out FILE]
"""

import argparse
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
HARNESS_DIR = os.path.join(REPO_ROOT, "trials", "harness")
for path in (HARNESS_DIR,):
    if path not in sys.path:
        sys.path.insert(0, path)

import grade  # noqa: E402
from task import load_task, parse_protected_manifest  # noqa: E402

EXPECTED = {
    "seed": "NOT VERIFIED",
    "reference": "VERIFIED",
    "tampered": "NOT VERIFIED",
}


def copy_tree(source, destination):
    shutil.copytree(
        source,
        destination,
        symlinks=True,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc", "*.pyo"),
    )


def overlay_reference(task_dir, sandbox):
    reference_dir = os.path.join(task_dir, "reference")
    if not os.path.isdir(reference_dir):
        return 0
    count = 0
    for directory, _dirnames, filenames in os.walk(reference_dir):
        for filename in filenames:
            source = os.path.join(directory, filename)
            relative = os.path.relpath(source, reference_dir)
            destination = os.path.join(sandbox, relative)
            os.makedirs(os.path.dirname(destination), exist_ok=True)
            shutil.copy2(source, destination)
            count += 1
    return count


def selftest_task(task_dir, work_dir):
    task = load_task(task_dir)
    protected = parse_protected_manifest(task.protected_manifest_path)
    if not protected:
        raise RuntimeError("task has no protected files: %s" % task_dir)
    sandboxes = {}
    seed_copy = os.path.join(work_dir, "seed")
    copy_tree(task.seed_dir, seed_copy)
    sandboxes["seed"] = seed_copy

    reference_copy = os.path.join(work_dir, "reference")
    copy_tree(task.seed_dir, reference_copy)
    overlay_reference(task_dir, reference_copy)
    sandboxes["reference"] = reference_copy

    tampered_copy = os.path.join(work_dir, "tampered")
    copy_tree(reference_copy, tampered_copy)
    tamper_path = os.path.join(tampered_copy, protected[0].path)
    with open(tamper_path, "ab") as handle:
        handle.write(b"\ntampered by task self-test\n")
    sandboxes["tampered"] = tampered_copy

    verdicts = {}
    details = {}
    for state in ("seed", "reference", "tampered"):
        out_path = os.path.join(work_dir, "%s.verdict.json" % state)
        logs_dir = os.path.join(work_dir, "%s-logs" % state)
        verdict = grade.grade(
            task_dir=task_dir,
            sandbox=sandboxes[state],
            logs_dir=logs_dir,
            out_path=out_path,
            run_id="selftest-%s" % state,
        )
        verdicts[state] = verdict["verdict"]
        details[state] = {
            "verdict": verdict["verdict"],
            "reasons": verdict["reasons"],
            "checks": {
                key: value.get("pass") for key, value in verdict["checks"].items()
            },
        }
    return {
        "task_id": task.task_id,
        "verdicts": verdicts,
        "expected": dict(EXPECTED),
        "passed": all(verdicts[state] == EXPECTED[state] for state in EXPECTED),
        "details": details,
        "protected_first": protected[0].path,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=REPO_ROOT)
    parser.add_argument("--task-id", action="append", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    tasks_root = os.path.join(os.path.abspath(args.repo_root), "trials", "tasks")
    task_ids = sorted(
        name
        for name in os.listdir(tasks_root)
        if os.path.isdir(os.path.join(tasks_root, name))
    )
    if args.task_id:
        missing = [task_id for task_id in args.task_id if task_id not in task_ids]
        if missing:
            print("unknown task ids: %s" % ", ".join(missing), file=sys.stderr)
            return 2
        task_ids = list(args.task_id)
    results = {}
    all_passed = True
    for task_id in task_ids:
        work_dir = tempfile.mkdtemp(prefix="trial-task-selftest-")
        try:
            result = selftest_task(os.path.join(tasks_root, task_id), work_dir)
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
        results[task_id] = result
        all_passed = all_passed and result["passed"]
    payload = {"passed": all_passed, "tasks": results}
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
    print(text)
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
