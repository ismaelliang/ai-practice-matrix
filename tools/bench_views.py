#!/usr/bin/env python3
"""Measure view-data export and live JSON API latency (median of 5 runs).

Run from the repo root after starting the views server, for example:

    python3 -m matrix views serve --host 127.0.0.1 --port 8782 &
    python3 tools/bench_views.py --base http://127.0.0.1:8782
"""
import argparse
import json
import os
import platform
import statistics
import sys
import time
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from matrix.loader import load_dataset  # noqa: E402
from matrix.view_data import build_view_data, dump_view_data, export_view_data  # noqa: E402

FAIL_LINE_MS = 500


def summarize(samples):
    return {
        "runs_ms": [round(value, 3) for value in samples],
        "median_ms": round(statistics.median(samples), 3),
        "min_ms": round(min(samples), 3),
        "max_ms": round(max(samples), 3),
        "count": len(samples),
    }


def bench_export(data_dir, runs):
    warm = export_view_data(data_dir)
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        result = export_view_data(data_dir)
        elapsed = (time.perf_counter() - start) * 1000
        assert result["meta"]["counts"] == warm["meta"]["counts"]
        samples.append(elapsed)
    # One diagnostic pass to name the limiter (not reported as the benchmark).
    start = time.perf_counter()
    dataset = load_dataset(data_dir)
    load_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    view = build_view_data(dataset)
    build_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    text = dump_view_data(view)
    dump_ms = (time.perf_counter() - start) * 1000
    return {
        **summarize(samples),
        "fail_line_ms": FAIL_LINE_MS,
        "limiter_breakdown_ms": {
            "load_dataset": round(load_ms, 3),
            "build_view_data": round(build_ms, 3),
            "dump_view_data": round(dump_ms, 3),
        },
        "json_bytes": len(text.encode("utf-8")),
        "counts": view["meta"]["counts"],
    }


def bench_http(base, runs):
    url = base.rstrip("/") + "/api/matrix.json"
    with urllib.request.urlopen(url, timeout=10) as response:
        warm = json.loads(response.read().decode("utf-8"))
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        with urllib.request.urlopen(url, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
        elapsed = (time.perf_counter() - start) * 1000
        assert payload["meta"]["counts"] == warm["meta"]["counts"]
        samples.append(elapsed)
    return {
        **summarize(samples),
        "fail_line_ms": FAIL_LINE_MS,
        "counts": warm["meta"]["counts"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default=str(REPO_ROOT / "data"))
    parser.add_argument("--base", default=None, help="running views server base URL")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--out", default=str(REPO_ROOT / "docs" / "verification" / "views-perf.json"))
    args = parser.parse_args()

    result = {
        "baseline": "new feature; no trunk command (n/a)",
        "fail_lines": {
            "export_or_api_median_ms": FAIL_LINE_MS,
            "initial_render_median_ms": 3000,
        },
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "cores": os.cpu_count(),
            "loadavg": list(os.getloadavg()) if hasattr(os, "getloadavg") else None,
        },
        "export": bench_export(args.data, args.runs),
    }
    if args.base:
        result["api"] = bench_http(args.base, args.runs)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    failures = []
    if result["export"]["median_ms"] > FAIL_LINE_MS:
        failures.append(f"export median {result['export']['median_ms']} ms > {FAIL_LINE_MS} ms")
    if "api" in result and result["api"]["median_ms"] > FAIL_LINE_MS:
        failures.append(f"api median {result['api']['median_ms']} ms > {FAIL_LINE_MS} ms")
    if failures:
        print("FAIL: " + "; ".join(failures), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
