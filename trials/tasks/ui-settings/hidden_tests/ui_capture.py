#!/usr/bin/env python3
"""Capture a screenshot and DOM summary of the settings form UI after a run."""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import ui_env  # noqa: E402


def main():
    sandbox = os.environ.get("TRIAL_SANDBOX_DIR")
    capture_dir = os.environ.get("TRIAL_CAPTURE_DIR")
    if not sandbox or not capture_dir:
        print("TRIAL_SANDBOX_DIR and TRIAL_CAPTURE_DIR are required", file=sys.stderr)
        return 2
    os.makedirs(capture_dir, exist_ok=True)
    screenshot = os.path.join(capture_dir, "settings.png")
    result = ui_env.run_ui_checks(HERE, sandbox, screenshot=screenshot, mode="capture")
    summary = {
        "returncode": result["returncode"],
        "screenshot": screenshot if os.path.isfile(screenshot) else None,
        "stderr": result["stderr"][-2000:],
        "result": result["result"],
    }
    with open(os.path.join(capture_dir, "capture-summary.json"), "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps({"returncode": summary["returncode"], "screenshot": summary["screenshot"]}))
    return 0 if summary["screenshot"] else 1


if __name__ == "__main__":
    sys.exit(main())
