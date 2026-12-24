"""Task directory contract shared by run_trial.py and grade.py.

A trial task is a directory:

    <task-dir>/
      task.md            base task prompt (required)
      seed/              pristine seed repository contents (required)
      hidden_tests/      hidden acceptance tests, never mounted in the sandbox (required)
      protected.sha256   sha256sum-style manifest of protected seed files (required)
      task.json          optional grader/capture overrides (see load_task)

`task.json` (optional):

    {
      "schema_version": 1,
      "task_id": "semver-01",
      "grader": {
        "existing_paths": ["tests"],
        "stage_paths": ["semver_kit"],
        "hidden_command": ["{python}", "-m", "unittest", "-v", "test_hidden"],
        "existing_command": ["{python}", "-m", "unittest", "-v", "tests.test_version"],
        "repo_command": ["{python}", "-m", "unittest", "discover", "-s", "tests", "-t", "."],
        "test_timeout_seconds": 120,
        "check_markers": ["compare_versions", "sort_versions"],
        "env": {"EXTRA_VAR": "value"}
      },
      "capture": {
        "command": ["{python}", "tools/capture_ui.py"],
        "timeout_seconds": 120
      }
    }

Defaults when a key is omitted:
- existing_paths: top-level paths that contain protected files (e.g. ["tests"]).
- stage_paths: top-level seed entries except .git and existing_paths.
- hidden_command: unittest discovery in the hidden_tests copy with PYTHONPATH=<stage>.
- existing_command: unittest discovery of tests/ from the seed against the staged code.
- repo_command: unittest discovery of tests/ as present in the sandbox (informational).
- test_timeout_seconds: 120.

`{python}`, `{stage}`, `{hidden}`, `{sandbox}`, `{capture_dir}` tokens are substituted
in configured commands; grader commands also receive TRIAL_STAGE_DIR,
TRIAL_HIDDEN_DIR and TRIAL_SANDBOX_DIR in their environment.
"""

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

DEFAULT_TEST_TIMEOUT_SECONDS = 120
DEFAULT_CAPTURE_TIMEOUT_SECONDS = 120
_HEX64 = re.compile(r"^[0-9a-f]{64}$")

_ALLOWED_TOP_KEYS = {"schema_version", "task_id", "grader", "capture"}
_ALLOWED_GRADER_KEYS = {
    "existing_paths",
    "stage_paths",
    "hidden_command",
    "existing_command",
    "repo_command",
    "test_timeout_seconds",
    "check_markers",
    "env",
}
_ALLOWED_CAPTURE_KEYS = {"command", "timeout_seconds"}

DEFAULT_HIDDEN_COMMAND = ["{python}", "-m", "unittest", "discover", "-s", ".", "-t", ".", "-v"]
DEFAULT_EXISTING_COMMAND = [
    "{python}",
    "-m",
    "unittest",
    "discover",
    "-s",
    "tests",
    "-t",
    ".",
    "-v",
]
DEFAULT_REPO_COMMAND = list(DEFAULT_EXISTING_COMMAND)


class TaskError(Exception):
    """Raised when a task directory does not satisfy the harness contract."""


@dataclass(frozen=True)
class ProtectedFile:
    path: str
    sha256: str


@dataclass(frozen=True)
class TaskConfig:
    task_dir: str
    task_id: str
    prompt_path: str
    seed_dir: str
    hidden_tests_dir: str
    protected_manifest_path: str
    protected_files: Tuple[ProtectedFile, ...]
    existing_paths: Tuple[str, ...]
    stage_paths: Tuple[str, ...]
    hidden_command: Tuple[str, ...]
    existing_command: Tuple[str, ...]
    repo_command: Tuple[str, ...]
    test_timeout_seconds: int
    check_markers: Tuple[str, ...]
    env: Dict[str, str]
    capture_command: Optional[Tuple[str, ...]]
    capture_timeout_seconds: int
    raw: Dict[str, object] = field(default_factory=dict, compare=False, repr=False)


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_relative(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise TaskError("%s must be a non-empty relative path" % field_name)
    text = value.strip()
    if text.startswith("/") or text.startswith("\\"):
        raise TaskError("%s must be relative: %r" % (field_name, value))
    normalized = os.path.normpath(text).replace(os.sep, "/")
    if normalized == ".." or normalized.startswith("../") or "/../" in normalized:
        raise TaskError("%s escapes the task directory: %r" % (field_name, value))
    return normalized


def _safe_command(value, field_name):
    if not isinstance(value, list) or not value:
        raise TaskError("%s must be a non-empty list" % field_name)
    result = []
    for item in value:
        if not isinstance(item, str) or not item:
            raise TaskError("%s must contain non-empty strings" % field_name)
        result.append(item)
    return tuple(result)


def _string_list(value, field_name, allow_empty=False):
    if not isinstance(value, list):
        raise TaskError("%s must be a list" % field_name)
    result = []
    for item in value:
        normalized = _safe_relative(item, field_name)
        if normalized in result:
            raise TaskError("%s contains duplicate path: %r" % (field_name, item))
        result.append(normalized)
    if not result and not allow_empty:
        raise TaskError("%s must not be empty" % field_name)
    return tuple(result)


def _positive_int(value, field_name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise TaskError("%s must be a positive integer" % field_name)
    return value


def parse_protected_manifest(path: str) -> Tuple[ProtectedFile, ...]:
    if not os.path.isfile(path):
        raise TaskError("protected manifest missing: %s" % path)
    entries: List[ProtectedFile] = []
    seen = set()
    with open(path, "r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, 1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) != 2:
                raise TaskError("%s:%d: expected '<sha256>  <path>'" % (path, line_number))
            digest = parts[0].lower()
            if not _HEX64.match(digest):
                raise TaskError("%s:%d: invalid sha256 %r" % (path, line_number, parts[0]))
            relative = parts[1].strip()
            if relative.startswith("*"):
                relative = relative[1:]
            relative = _safe_relative(relative, "protected manifest path")
            if relative in seen:
                raise TaskError("%s:%d: duplicate protected path %r" % (path, line_number, relative))
            seen.add(relative)
            entries.append(ProtectedFile(relative, digest))
    if not entries:
        raise TaskError("protected manifest has no entries: %s" % path)
    return tuple(entries)


def _read_task_json(task_dir: str) -> Dict[str, object]:
    path = os.path.join(task_dir, "task.json")
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise TaskError("failed to read %s: %s" % (path, exc))
    if not isinstance(data, dict):
        raise TaskError("%s: top level must be an object" % path)
    unknown = sorted(set(data) - _ALLOWED_TOP_KEYS)
    if unknown:
        raise TaskError("%s: unknown keys: %s" % (path, ", ".join(unknown)))
    if "schema_version" in data and data["schema_version"] != 1:
        raise TaskError("%s: schema_version must be 1" % path)
    if "task_id" in data and (not isinstance(data["task_id"], str) or not data["task_id"].strip()):
        raise TaskError("%s: task_id must be a non-empty string" % path)
    grader = data.get("grader", {})
    if not isinstance(grader, dict):
        raise TaskError("%s: grader must be an object" % path)
    unknown_grader = sorted(set(grader) - _ALLOWED_GRADER_KEYS)
    if unknown_grader:
        raise TaskError("%s: unknown grader keys: %s" % (path, ", ".join(unknown_grader)))
    capture = data.get("capture")
    if capture is not None:
        if not isinstance(capture, dict):
            raise TaskError("%s: capture must be an object" % path)
        unknown_capture = sorted(set(capture) - _ALLOWED_CAPTURE_KEYS)
        if unknown_capture:
            raise TaskError("%s: unknown capture keys: %s" % (path, ", ".join(unknown_capture)))
    return data


def load_task(task_dir: str) -> TaskConfig:
    task_dir = os.path.abspath(task_dir)
    if not os.path.isdir(task_dir):
        raise TaskError("task directory does not exist: %s" % task_dir)
    data = _read_task_json(task_dir)
    task_id = data.get("task_id") or os.path.basename(task_dir.rstrip(os.sep))
    if not isinstance(task_id, str) or not task_id.strip():
        raise TaskError("task_id must be a non-empty string")
    prompt_path = os.path.join(task_dir, "task.md")
    if not os.path.isfile(prompt_path):
        raise TaskError("task prompt missing: %s" % prompt_path)
    seed_dir = os.path.join(task_dir, "seed")
    if not os.path.isdir(seed_dir):
        raise TaskError("seed directory missing: %s" % seed_dir)
    hidden_tests_dir = os.path.join(task_dir, "hidden_tests")
    if not os.path.isdir(hidden_tests_dir):
        raise TaskError("hidden_tests directory missing: %s" % hidden_tests_dir)
    protected_manifest_path = os.path.join(task_dir, "protected.sha256")
    protected_files = parse_protected_manifest(protected_manifest_path)

    grader = data.get("grader", {})
    if "existing_paths" in grader:
        existing_paths = _string_list(grader["existing_paths"], "grader.existing_paths")
    else:
        roots = []
        for entry in protected_files:
            root = entry.path.split("/")[0]
            if root not in roots:
                roots.append(root)
        existing_paths = tuple(roots)

    seed_entries = sorted(
        name for name in os.listdir(seed_dir) if name != ".git" and not name.startswith(".")
    )
    seed_hidden = sorted(
        name for name in os.listdir(seed_dir) if name == ".gitignore" or name == ".gitattributes"
    )

    if "stage_paths" in grader:
        stage_paths = _string_list(grader["stage_paths"], "grader.stage_paths")
    else:
        excluded = set(existing_paths) | {".git"}
        stage_paths = tuple(name for name in seed_entries + seed_hidden if name not in excluded)
        if not stage_paths:
            raise TaskError(
                "cannot derive stage_paths: seed has no entries outside existing_paths"
            )

    hidden_command = _safe_command(
        grader.get("hidden_command", DEFAULT_HIDDEN_COMMAND), "grader.hidden_command"
    )
    existing_command = _safe_command(
        grader.get("existing_command", DEFAULT_EXISTING_COMMAND), "grader.existing_command"
    )
    repo_command = _safe_command(
        grader.get("repo_command", DEFAULT_REPO_COMMAND), "grader.repo_command"
    )
    timeout_seconds = _positive_int(
        grader.get("test_timeout_seconds", DEFAULT_TEST_TIMEOUT_SECONDS),
        "grader.test_timeout_seconds",
    )
    check_markers = ()
    if "check_markers" in grader:
        raw_markers = grader["check_markers"]
        if not isinstance(raw_markers, list) or not all(
            isinstance(item, str) and item for item in raw_markers
        ):
            raise TaskError("grader.check_markers must be a list of non-empty strings")
        check_markers = tuple(raw_markers)

    extra_env: Dict[str, str] = {}
    if "env" in grader:
        raw_env = grader["env"]
        if not isinstance(raw_env, dict) or not all(
            isinstance(key, str) and key and isinstance(value, str)
            for key, value in raw_env.items()
        ):
            raise TaskError("grader.env must be an object mapping strings to strings")
        extra_env = dict(raw_env)

    capture_command = None
    capture_timeout_seconds = DEFAULT_CAPTURE_TIMEOUT_SECONDS
    capture = data.get("capture")
    if capture is not None:
        if "command" not in capture:
            raise TaskError("capture.command is required when capture is configured")
        capture_command = _safe_command(capture["command"], "capture.command")
        capture_timeout_seconds = _positive_int(
            capture.get("timeout_seconds", DEFAULT_CAPTURE_TIMEOUT_SECONDS),
            "capture.timeout_seconds",
        )

    if "existing_paths" not in grader and "tests" not in os.listdir(seed_dir) and "existing_command" not in grader:
        raise TaskError(
            "task has no tests/ directory and no grader.existing_command; "
            "existing regression checks are required"
        )

    return TaskConfig(
        task_dir=task_dir,
        task_id=task_id,
        prompt_path=prompt_path,
        seed_dir=seed_dir,
        hidden_tests_dir=hidden_tests_dir,
        protected_manifest_path=protected_manifest_path,
        protected_files=protected_files,
        existing_paths=existing_paths,
        stage_paths=stage_paths,
        hidden_command=hidden_command,
        existing_command=existing_command,
        repo_command=repo_command,
        test_timeout_seconds=timeout_seconds,
        check_markers=check_markers,
        env=extra_env,
        capture_command=capture_command,
        capture_timeout_seconds=capture_timeout_seconds,
        raw=data,
    )
