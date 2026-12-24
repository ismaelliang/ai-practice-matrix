#!/usr/bin/env python3
"""Performance probe for the trial harness.

Measures (5 runs each, median and range):
- wrapper overhead: the isolation wrapper launching the trivial command
  `/bin/true` (namespace setup + mount + pivot_root + exec, no agent)
- grader single-run time: grade.grade on the self-test reference sandbox

Fail lines: wrapper median > 2000 ms, grader median > 10000 ms, or either
median > 2x a recorded baseline (--baseline, or the default
perf_baseline.json when comparing).

Usage:
    python3 trials/harness/perf_probe.py --write-baseline
    python3 trials/harness/perf_probe.py --compare
"""

import argparse
import datetime
import json
import os
import shutil
import statistics
import sys
import tempfile
import time

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import grade  # noqa: E402
import isolation  # noqa: E402
import selftest_grader  # noqa: E402

DEFAULT_BASELINE_PATH = os.path.join(HARNESS_DIR, "perf_baseline.json")
WRAPPER_LIMIT_MS = 2000.0
GRADER_LIMIT_MS = 10000.0
BASELINE_RATIO_LIMIT = 2.0


def _summary_ms(values):
    return {
        "median_ms": round(float(statistics.median(values)), 2),
        "min_ms": round(float(min(values)), 2),
        "max_ms": round(float(max(values)), 2),
        "values_ms": [round(float(value), 2) for value in values],
    }


def measure(runs=5):
    wrapper_values = []
    grader_values = []
    temp = tempfile.mkdtemp(prefix="trial-perf-")
    try:
        workspace = os.path.join(temp, "workspace")
        os.makedirs(workspace)
        load_before = list(os.getloadavg())
        for _ in range(runs):
            result = isolation.run_isolated_command(
                ["/usr/bin/true"],
                workspace=workspace,
                env={"PATH": "/usr/bin:/bin", "HOME": "/home/agent", "TERM": "dumb"},
                timeout_seconds=20,
                network_target=None,
                extra_ro_paths=[],
            )
            if result.get("launch_error") or result.get("exit_code") != 0:
                raise RuntimeError(
                    "wrapper probe failed: launch_error=%r exit_code=%r"
                    % (result.get("launch_error"), result.get("exit_code"))
                )
            wrapper_values.append(result["wall_seconds_measured"] * 1000.0)

        task_dir = selftest_grader.build_fixture(temp)
        reference = os.path.join(temp, "reference")
        shutil.copytree(
            os.path.join(task_dir, "seed"),
            reference,
            symlinks=True,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc"),
        )
        with open(os.path.join(reference, "calc", "core.py"), "w", encoding="utf-8") as handle:
            handle.write(selftest_grader.REFERENCE_CORE)
        for index in range(runs):
            started = time.monotonic()
            verdict = grade.grade(
                task_dir=task_dir,
                sandbox=reference,
                logs_dir=os.path.join(temp, "logs-%d" % index),
                out_path=os.path.join(temp, "verdict-%d.json" % index),
                run_id="perf-%d" % index,
            )
            elapsed_ms = (time.monotonic() - started) * 1000.0
            if verdict["verdict"] != "VERIFIED":
                raise RuntimeError("grader perf probe reference run was %s" % verdict["verdict"])
            grader_values.append(elapsed_ms)
        load_after = list(os.getloadavg())
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    wrapper = _summary_ms(wrapper_values)
    grader = _summary_ms(grader_values)
    return {
        "schema_version": 1,
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "runs": runs,
        "wrapper_overhead": dict(wrapper, limit_ms=WRAPPER_LIMIT_MS),
        "grader_single_run": dict(grader, limit_ms=GRADER_LIMIT_MS),
        "environment": {
            "cpu_count": os.cpu_count(),
            "loadavg_before": load_before,
            "loadavg_after": load_after,
        },
        "probe_note": (
            "wrapper_overhead times isolation.run_isolated_command(['/usr/bin/true']) "
            "(namespace setup, mounts, pivot_root, exec; no agent). "
            "grader_single_run times grade.grade on the self-test reference sandbox."
        ),
    }


def evaluate(result, baseline=None):
    failures = []
    wrapper = result["wrapper_overhead"]
    grader = result["grader_single_run"]
    if wrapper["median_ms"] > WRAPPER_LIMIT_MS:
        failures.append(
            "wrapper median %.2f ms exceeds limit %.0f ms" % (wrapper["median_ms"], WRAPPER_LIMIT_MS)
        )
    if grader["median_ms"] > GRADER_LIMIT_MS:
        failures.append(
            "grader median %.2f ms exceeds limit %.0f ms" % (grader["median_ms"], GRADER_LIMIT_MS)
        )
    if baseline:
        for key, label in (("wrapper_overhead", "wrapper"), ("grader_single_run", "grader")):
            base_median = (baseline.get(key) or {}).get("median_ms")
            if isinstance(base_median, (int, float)) and base_median > 0:
                ratio = result[key]["median_ms"] / base_median
                if ratio > BASELINE_RATIO_LIMIT:
                    failures.append(
                        "%s median %.2f ms is %.2fx recorded baseline %.2f ms (limit 2x)"
                        % (label, result[key]["median_ms"], ratio, base_median)
                    )
    result["baseline"] = baseline
    result["failures"] = failures
    result["passed"] = not failures
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--write-baseline", action="store_true")
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--baseline", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    result = measure(args.runs)
    baseline = None
    baseline_path = args.baseline or DEFAULT_BASELINE_PATH
    if args.compare and os.path.isfile(baseline_path):
        with open(baseline_path, "r", encoding="utf-8") as handle:
            baseline = json.load(handle)
    result = evaluate(result, baseline)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
    if args.write_baseline:
        with open(DEFAULT_BASELINE_PATH, "w", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    print(text)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
