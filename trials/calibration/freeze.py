#!/usr/bin/env python3
"""Freeze the selected task suite, prompts and grading rubric by SHA-256.

`frozen.json` pins every file that defines the calibrated trial protocol:
the manifest, all candidate task directories (task.md, seed, hidden tests,
reference solutions, protected hashes, task.json, README), the base/sham
prompts, the prompt registry and its generator, the grader, and the
verify-inside-loop method card. `--check` fails when any pinned file changed,
is missing, or a new file appeared under trials/tasks/.
"""

import argparse
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_OUT = os.path.join(HERE, "frozen.json")
IGNORE_DIRS = {".git", "__pycache__", ".pytest_cache"}
IGNORE_SUFFIXES = (".pyc", ".pyo")
FIXED_FILES = (
    "trials/manifest.yaml",
    "trials/harness/prompts/base_task.txt",
    "trials/harness/prompts/sham_addendum.txt",
    "trials/harness/prompt_registry.json",
    "trials/harness/prompt_registry.py",
    "trials/harness/grade.py",
    "data/method_cards/verify-inside-loop.yaml",
)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compute_hashes(repo_root=REPO_ROOT):
    repo_root = os.path.abspath(repo_root)
    hashes = {}
    for relative in FIXED_FILES:
        path = os.path.join(repo_root, relative)
        if not os.path.isfile(path):
            raise FileNotFoundError("frozen input missing: %s" % relative)
        hashes[relative] = sha256_file(path)
    tasks_root = os.path.join(repo_root, "trials", "tasks")
    if not os.path.isdir(tasks_root):
        raise FileNotFoundError("tasks directory missing: trials/tasks")
    for directory, dirnames, filenames in os.walk(tasks_root):
        dirnames[:] = sorted(name for name in dirnames if name not in IGNORE_DIRS)
        for filename in sorted(filenames):
            if filename.endswith(IGNORE_SUFFIXES):
                continue
            path = os.path.join(directory, filename)
            relative = os.path.relpath(path, repo_root).replace(os.sep, "/")
            hashes[relative] = sha256_file(path)
    return dict(sorted(hashes.items()))


def write_frozen(out_path=DEFAULT_OUT, repo_root=REPO_ROOT):
    hashes = compute_hashes(repo_root)
    payload = {
        "schema_version": 1,
        "frozen_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "description": (
            "Pinned manifest, task directories (seed, task.md, hidden tests, reference, "
            "protected hashes, task.json, README), base/sham prompts, prompt registry and "
            "generator, grader, and verify-inside-loop method card. Update only when the "
            "trial protocol is intentionally re-frozen."
        ),
        "files": hashes,
    }
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False, sort_keys=True)
        handle.write("\n")
    return payload


def check_frozen(frozen_path=DEFAULT_OUT, repo_root=REPO_ROOT):
    errors = []
    try:
        with open(frozen_path, "r", encoding="utf-8") as handle:
            frozen = json.load(handle)
    except (OSError, ValueError) as exc:
        return ["failed to read frozen manifest: %s" % exc]
    pinned = frozen.get("files")
    if not isinstance(pinned, dict):
        return ["frozen manifest has no files map"]
    current = compute_hashes(repo_root)
    for path in sorted(set(pinned) | set(current)):
        if path not in current:
            errors.append("frozen file missing: %s" % path)
        elif path not in pinned:
            errors.append("unfrozen file added: %s" % path)
        elif pinned[path] != current[path]:
            errors.append(
                "frozen file changed: %s (pinned %s, current %s)"
                % (path, pinned[path], current[path])
            )
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=REPO_ROOT)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.check:
        errors = check_frozen(args.out, os.path.abspath(args.repo_root))
        if errors:
            for error in errors:
                print("FAIL: " + error, file=sys.stderr)
            return 1
        print("OK: frozen task suite matches working tree")
        return 0
    payload = write_frozen(args.out, os.path.abspath(args.repo_root))
    print(
        json.dumps(
            {"written": args.out, "files": len(payload["files"])}, ensure_ascii=False
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
