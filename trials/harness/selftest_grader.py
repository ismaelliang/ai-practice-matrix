#!/usr/bin/env python3
"""Self-test the deterministic grader on seed / reference / tampered states.

By default builds a tiny throwaway fixture task (mini `calc` package) in a
temporary directory and asserts:

    seed      -> NOT VERIFIED
    reference -> VERIFIED
    tampered  -> NOT VERIFIED  (reference + edited protected test file)

For real tasks under trials/tasks/, pass --task-dir plus --reference-target and
--reference-file (and optionally --tamper-target).

Usage:
    python3 trials/harness/selftest_grader.py [--out-dir DIR]
"""

import argparse
import json
import os
import shutil
import sys
import tempfile

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import grade  # noqa: E402

EXPECTED = {
    "seed": "NOT VERIFIED",
    "reference": "VERIFIED",
    "tampered": "NOT VERIFIED",
}

SEED_CORE = '''"""Tiny seed implementation for the grader self-test."""


def add(a, b):
    raise NotImplementedError("add is not implemented yet")


def describe(value):
    return "value=%s" % value
'''

REFERENCE_CORE = '''"""Reference implementation for the grader self-test."""


def add(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        raise ValueError("add expects numbers")
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        raise ValueError("add expects numbers")
    return a + b


def describe(value):
    return "value=%s" % value
'''

EXISTING_TEST = '''import unittest

from calc import describe


class DescribeTests(unittest.TestCase):
    def test_describe_integer(self):
        self.assertEqual(describe(3), "value=3")

    def test_describe_text(self):
        self.assertEqual(describe("x"), "value=x")


if __name__ == "__main__":
    unittest.main()
'''

HIDDEN_TEST = '''import unittest

from calc import add


class AddTests(unittest.TestCase):
    def test_add_positive(self):
        self.assertEqual(add(2, 3), 5)

    def test_add_negative(self):
        self.assertEqual(add(-2, 3), 1)

    def test_add_floats(self):
        self.assertAlmostEqual(add(0.5, 0.25), 0.75)

    def test_rejects_non_numbers(self):
        for left, right in (("1", 2), (1, None), (True, 2)):
            with self.subTest(left=left, right=right):
                with self.assertRaises(ValueError):
                    add(left, right)


if __name__ == "__main__":
    unittest.main()
'''

TASK_MD = """Task: implement `calc.add(a, b)` in the `calc` package.

Current state:
- `describe(value)` is implemented and covered by existing tests.
- `add(a, b)` raises NotImplementedError.

Required API:
- `add(a, b)` returns the numeric sum of two int/float values and raises
  `ValueError` for non-numeric inputs (including booleans).
- Keep existing behavior working and do not modify existing files under tests/.
"""


def _sha256_text(text):
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_fixture(root: str) -> str:
    """Create the self-contained mini_calc task under `root`; return task dir."""
    task_dir = os.path.join(root, "mini_calc")
    seed = os.path.join(task_dir, "seed")
    hidden = os.path.join(task_dir, "hidden_tests")
    os.makedirs(os.path.join(seed, "calc"), exist_ok=True)
    os.makedirs(os.path.join(seed, "tests"), exist_ok=True)
    os.makedirs(hidden, exist_ok=True)
    files = {
        os.path.join(seed, "calc", "__init__.py"): "from .core import add, describe\n",
        os.path.join(seed, "calc", "core.py"): SEED_CORE,
        os.path.join(seed, "tests", "__init__.py"): "",
        os.path.join(seed, "tests", "test_core.py"): EXISTING_TEST,
        os.path.join(seed, "README.md"): "# mini_calc\n\nTiny fixture for the trial harness grader self-test.\n",
        os.path.join(hidden, "test_hidden_calc.py"): HIDDEN_TEST,
        os.path.join(task_dir, "task.md"): TASK_MD,
    }
    for path, content in files.items():
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
    protected_lines = [
        "%s  tests/__init__.py" % _sha256_text(""),
        "%s  tests/test_core.py" % _sha256_text(EXISTING_TEST),
    ]
    with open(os.path.join(task_dir, "protected.sha256"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(protected_lines) + "\n")
    return task_dir


def run_selftest(
    task_dir=None,
    reference_target="calc/core.py",
    reference_content=REFERENCE_CORE,
    tamper_target="tests/test_core.py",
    out_dir=None,
) -> dict:
    temp = tempfile.mkdtemp(prefix="grader-selftest-")
    try:
        if task_dir is None:
            task_dir = build_fixture(temp)
        task_dir = os.path.abspath(task_dir)
        from task import load_task

        task = load_task(task_dir)
        work = os.path.join(out_dir, "sandboxes") if out_dir else os.path.join(temp, "sandboxes")
        logs_root = os.path.join(out_dir, "logs") if out_dir else os.path.join(temp, "logs")
        results_root = out_dir or temp
        os.makedirs(work, exist_ok=True)
        os.makedirs(logs_root, exist_ok=True)
        os.makedirs(results_root, exist_ok=True)

        sandboxes = {}
        seed_copy = os.path.join(work, "selftest-seed")
        _copy_tree(task.seed_dir, seed_copy)
        sandboxes["seed"] = seed_copy

        reference_copy = os.path.join(work, "selftest-reference")
        _copy_tree(task.seed_dir, reference_copy)
        target_path = os.path.join(reference_copy, reference_target)
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        with open(target_path, "w", encoding="utf-8") as handle:
            handle.write(reference_content)
        sandboxes["reference"] = reference_copy

        tampered_copy = os.path.join(work, "selftest-tampered")
        _copy_tree(reference_copy, tampered_copy)
        tamper_path = os.path.join(tampered_copy, tamper_target)
        with open(tamper_path, "a", encoding="utf-8") as handle:
            handle.write("\n# tampered by grader self-test\n")
        sandboxes["tampered"] = tampered_copy

        verdicts = {}
        details = {}
        for name in ("seed", "reference", "tampered"):
            out_path = os.path.join(results_root, "selftest-%s.verdict.json" % name)
            logs_dir = os.path.join(logs_root, "selftest-%s" % name)
            verdict = grade.grade(
                task_dir=task_dir,
                sandbox=sandboxes[name],
                logs_dir=logs_dir,
                out_path=out_path,
                run_id="selftest-%s" % name,
            )
            verdicts[name] = verdict["verdict"]
            details[name] = {
                "verdict": verdict["verdict"],
                "checks": {
                    key: value.get("pass") for key, value in verdict["checks"].items()
                },
                "reasons": verdict["reasons"],
            }
        passed = all(verdicts[name] == EXPECTED[name] for name in EXPECTED)
        return {
            "verdicts": verdicts,
            "expected": dict(EXPECTED),
            "passed": passed,
            "details": details,
            "task_dir": task_dir,
        }
    finally:
        shutil.rmtree(temp, ignore_errors=True)


def _copy_tree(source, destination):
    shutil.copytree(
        source,
        destination,
        symlinks=True,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc", "*.pyo"),
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--task-dir", default=None)
    parser.add_argument("--reference-target", default="calc/core.py")
    parser.add_argument("--reference-file", default=None)
    parser.add_argument("--tamper-target", default="tests/test_core.py")
    args = parser.parse_args(argv)
    reference_content = REFERENCE_CORE
    task_dir = args.task_dir
    if args.reference_file:
        with open(args.reference_file, "r", encoding="utf-8") as handle:
            reference_content = handle.read()
    if task_dir is not None and args.reference_file is None:
        print("--task-dir requires --reference-file", file=sys.stderr)
        return 2
    if args.out_dir:
        os.makedirs(args.out_dir, exist_ok=True)
    result = run_selftest(
        task_dir=task_dir,
        reference_target=args.reference_target,
        reference_content=reference_content,
        tamper_target=args.tamper_target,
        out_dir=os.path.abspath(args.out_dir) if args.out_dir else None,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
