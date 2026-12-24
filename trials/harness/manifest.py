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
_ALLOWED_ROOT_KEYS = {"schema_version", "tasks", "candidates"}
_ALLOWED_TASK_KEYS = {"id", "path", "notes"}
_ALLOWED_CANDIDATE_KEYS = {
    "id",
    "path",
    "status",
    "kind",
    "baseline_pass_rate",
    "baseline_verified",
    "baseline_runs",
    "reason",
}
_CANDIDATE_STATUSES = ("selected", "rejected")
_CANDIDATE_KINDS = ("ui_browser", "python_stdlib")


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


def _load_candidates(raw_candidates, repo_root, selected_task_ids):
    if raw_candidates is None:
        return []
    if not isinstance(raw_candidates, list) or not raw_candidates:
        raise ManifestError("manifest.candidates must be a non-empty list")
    candidates = []
    seen_ids = set()
    for index, raw_candidate in enumerate(raw_candidates, 1):
        if not isinstance(raw_candidate, dict):
            raise ManifestError("manifest candidate %d must be a mapping" % index)
        unknown = sorted(set(raw_candidate) - _ALLOWED_CANDIDATE_KEYS)
        if unknown:
            raise ManifestError(
                "manifest candidate %d has unknown keys: %s" % (index, ", ".join(unknown))
            )
        candidate_id = raw_candidate.get("id")
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            raise ManifestError("manifest candidate %d has no id" % index)
        candidate_id = candidate_id.strip()
        if candidate_id in seen_ids:
            raise ManifestError("duplicate manifest candidate id: %s" % candidate_id)
        seen_ids.add(candidate_id)
        status = raw_candidate.get("status")
        if status not in _CANDIDATE_STATUSES:
            raise ManifestError(
                "manifest candidate %s status must be one of %s"
                % (candidate_id, ", ".join(_CANDIDATE_STATUSES))
            )
        reason = raw_candidate.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            raise ManifestError("manifest candidate %s has no reason" % candidate_id)
        kind = raw_candidate.get("kind")
        if kind is not None and kind not in _CANDIDATE_KINDS:
            raise ManifestError(
                "manifest candidate %s kind must be one of %s"
                % (candidate_id, ", ".join(_CANDIDATE_KINDS))
            )
        rate = raw_candidate.get("baseline_pass_rate")
        if rate is not None:
            if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not 0 <= rate <= 1:
                raise ManifestError(
                    "manifest candidate %s baseline_pass_rate must be between 0 and 1"
                    % candidate_id
                )
        verified = raw_candidate.get("baseline_verified")
        runs = raw_candidate.get("baseline_runs")
        for label, value in (("baseline_verified", verified), ("baseline_runs", runs)):
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ManifestError(
                    "manifest candidate %s %s must be a non-negative integer"
                    % (candidate_id, label)
                )
        if verified is not None and runs is not None and verified > runs:
            raise ManifestError(
                "manifest candidate %s baseline_verified exceeds baseline_runs"
                % candidate_id
            )
        raw_path = raw_candidate.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise ManifestError("manifest candidate %s has no path" % candidate_id)
        path = raw_path if os.path.isabs(raw_path) else os.path.join(repo_root, raw_path)
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            raise ManifestError(
                "manifest candidate %s path not found: %s" % (candidate_id, path)
            )
        try:
            task = load_task(path)
        except TaskError as exc:
            raise ManifestError("manifest candidate %s is invalid: %s" % (candidate_id, exc))
        if task.task_id != candidate_id:
            raise ManifestError(
                "manifest candidate id %r does not match task directory task_id %r"
                % (candidate_id, task.task_id)
            )
        candidates.append(
            {
                "id": candidate_id,
                "path": path,
                "status": status,
                "kind": kind,
                "baseline_pass_rate": rate,
                "baseline_verified": verified,
                "baseline_runs": runs,
                "reason": reason.strip(),
                "task": task,
            }
        )
    selected_from_candidates = {
        candidate["id"] for candidate in candidates if candidate["status"] == "selected"
    }
    if selected_from_candidates != selected_task_ids:
        missing = sorted(selected_task_ids - selected_from_candidates)
        extra = sorted(selected_from_candidates - selected_task_ids)
        parts = []
        if missing:
            parts.append("manifest.tasks not marked selected in candidates: %s" % ", ".join(missing))
        if extra:
            parts.append("selected candidates missing from manifest.tasks: %s" % ", ".join(extra))
        raise ManifestError("; ".join(parts))
    return candidates


def load_manifest_document(manifest_path, repo_root=REPO_ROOT):
    manifest_path = os.path.abspath(manifest_path)
    repo_root = os.path.abspath(repo_root)
    data = _load_data(manifest_path)
    if not isinstance(data, dict):
        raise ManifestError("manifest top level must be a mapping")
    unknown = sorted(set(data) - _ALLOWED_ROOT_KEYS)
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
    candidates = _load_candidates(data.get("candidates"), repo_root, seen_ids)
    return entries, candidates


def load_manifest(manifest_path, repo_root=REPO_ROOT):
    entries, _candidates = load_manifest_document(manifest_path, repo_root)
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
        entries, candidates = load_manifest_document(args.manifest, args.repo_root)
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
                "candidates": [
                    {
                        "id": candidate["id"],
                        "status": candidate["status"],
                        "kind": candidate["kind"],
                        "baseline_pass_rate": candidate["baseline_pass_rate"],
                    }
                    for candidate in candidates
                ],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
