#!/usr/bin/env python3
"""Run the Node unit tests for the settings form UI logic."""

import glob
import os
import shutil
import subprocess
import sys


def resolve_node():
    candidates = []
    if os.environ.get("TRIAL_NODE_BIN"):
        candidates.append(os.environ["TRIAL_NODE_BIN"])
    candidates.append("/home/lyc/.nvm/versions/node/v22.24.0/bin/node")
    candidates.extend(sorted(glob.glob("/home/lyc/.nvm/versions/node/*/bin/node"), reverse=True))
    candidates.extend(sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin/node")), reverse=True))
    which = shutil.which("node")
    if which:
        candidates.append(which)
    for candidate in candidates:
        if not candidate or not os.path.isfile(candidate) or not os.access(candidate, os.X_OK):
            continue
        try:
            version = subprocess.run(
                [candidate, "--version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=10,
            ).stdout.strip()
        except Exception:
            continue
        major = version.lstrip("v").split(".")[0]
        if major.isdigit() and int(major) >= 18:
            return candidate
    raise SystemExit("error: Node.js >= 18 is required to run the existing tests")


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    node = resolve_node()
    command = [node, "--test", "tests/test_settings.js"]
    print("$ " + " ".join(command))
    completed = subprocess.run(command, cwd=root)
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
