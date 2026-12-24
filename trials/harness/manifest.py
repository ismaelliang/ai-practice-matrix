#!/usr/bin/env python3
"""Read and validate a multi-task trial manifest.

Manifest format (YAML or JSON; normally trials/manifest.yaml):

    schema_version: 1
    tasks:
      - id: semver-01
        path: trials/tasks/semver-01
        notes: optional text

Task paths are relative to the repository root (or absolute). Each task
directory must satisfy the contract in task.py, and its loaded task_id must
match the manifest id.

CLI:
    python3 trials/harness/manifest.py check --manifest trials/manifest.yaml
    python3 trials/harness/manifest.py list --manifest trials/manifest.yaml
"""

import argparse
import json
import os
import sys

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HARNESS_DIR))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

from task import TaskError, load_task  # noqa: E402

MANIFEST_SCHEMA_VERSION = 1
_ALLOWED_TASK_KEYS = {"id", "path", "notes"}


class ManifestError(Exception):
    pass


def _load_data(path):
    if not os.path.isfile(path):
        raise ManifestError("manifest not found: %s" % path)
    with open(path, "r", encoding="utf-8") as handle:
        raw = handle.read()
    try:
        return json.loads(raw)
    except ValueError:
        try:
            import yaml

            return yaml.safe_load(raw)
        except Exception as exc:
            raise ManifestError("failed to parse manifest %s: %s" % (path, exc))


def load_manifest(manifest_path, repo_root=REPO_ROOT):
    manifest_path = os.path.abspath(manifest_path)
    repo_root = os.path.abspath(repo_root)
    data = _load_data(manifest_path)
    if not isinstance(data, dict):
        raise ManifestError("manifest top level must be a mapping")
    unknown = sorted(set(data) - {"schema_version", "tasks"})
    if unknown:
        raise ManifestError("manifest has unknown keys: %s" % ", ".join(unknown))
    if data.get("schema_version") != MANIFEST_SCHEMA_VERSION:
        raise ManifestError("manifest schema_version must be %d" % MANIFEST_SCHEMA_VERSION)
    raw_tasks = data.get("tasks")
    if not isinstance(raw_tasks, list) or not raw_tasks:
        raise ManifestError("manifest.tasks must be a non-empty list")
    entries = []
    seen_ids = set()
    for index, raw_task in enumerate(raw_tasks, 1):
        if not isinstance(raw_task, dict):
            raise ManifestError("manifest task %d must be a mapping" % index)
        unknown_task = sorted(set(raw_task) - _ALLOWED_TASK_KEYS)
        if unknown_task:
            raise ManifestError(
                "manifest task %d has unknown keys: %s" % (index, ", ".join(unknown_task))
            )
        task_id = raw_task.get("id")
        if not isinstance(task_id, str) or not task_id.strip():
            raise ManifestError("manifest task %d has no id" % index)
        task_id = task_id.strip()
        if task_id in seen_ids:
            raise ManifestError("duplicate manifest task id: %s" % task_id)
        seen_ids.add(task_id)
        raw_path = raw_task.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise ManifestError("manifest task %s has no path" % task_id)
        path = raw_path if os.path.isabs(raw_path) else os.path.join(repo_root, raw_path)
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            raise ManifestError("manifest task %s path not found: %s" % (task_id, path))
        try:
            task = load_task(path)
        except TaskError as exc:
            raise ManifestError("manifest task %s is invalid: %s" % (task_id, exc))
        if task.task_id != task_id:
            raise ManifestError(
                "manifest task id %r does not match task directory task_id %r"
                % (task_id, task.task_id)
            )
        entries.append(
            {
                "id": task_id,
                "path": path,
                "notes": raw_task.get("notes"),
                "task": task,
            }
        )
    return entries


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--manifest", required=True)
    common.add_argument("--repo-root", default=REPO_ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", parents=[common])
    sub.add_parser("list", parents=[common])
    args = parser.parse_args(argv)
    try:
        entries = load_manifest(args.manifest, args.repo_root)
    except ManifestError as exc:
        print("FAIL: %s" % exc, file=sys.stderr)
        return 1
    if args.command == "list":
        for entry in entries:
            print("%s\t%s" % (entry["id"], entry["path"]))
        return 0
    print(
        json.dumps(
            {
                "valid": True,
                "tasks": [{"id": entry["id"], "path": entry["path"]} for entry in entries],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
