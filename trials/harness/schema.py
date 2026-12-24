#!/usr/bin/env python3
"""Artifact schema validation for one trial run.

Validates the required artifact files, record.json and verdict.json structure,
internal hash consistency (prompt + per-artifact SHA-256), and that blind
artifacts contain no arm label.

CLI:
    python3 trials/harness/schema.py validate --run-dir runs/run-01
    python3 trials/harness/schema.py validate --artifacts-dir runs/run-01/artifacts --run-id run-01
"""

import argparse
import hashlib
import json
import os
import re
import sys

SCHEMA_VERSION = 1
VERDICTS = ("VERIFIED", "NOT VERIFIED", "INCONCLUSIVE")
REQUIRED_ARTIFACTS = (
    "prompt.txt",
    "record.json",
    "transcript.jsonl",
    "agent-final-message.txt",
    "git-diff.patch",
    "git-diff-stat.txt",
    "git-status.txt",
    "git-log.txt",
    "untracked-files.txt",
    "hidden-grader.log",
    "existing-tests.log",
    "repo-tests.log",
    "verdict.json",
    "claude.stderr.log",
    "grader.stdout.log",
    "grader.stderr.log",
)
RECORDED_ARTIFACTS = tuple(name for name in REQUIRED_ARTIFACTS if name != "record.json")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_DETERMINATE_CHECK_KEYS = (
    "hidden_tests",
    "existing_tests",
    "protected_files_intact",
    "diff_nonempty",
    "repo_tests_as_present",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def artifact_presence(artifacts_dir: str) -> dict:
    presence = {}
    for name in RECORDED_ARTIFACTS:
        path = os.path.join(artifacts_dir, name)
        exists = os.path.isfile(path)
        presence[name] = {
            "path": name,
            "exists": exists,
            "bytes": os.path.getsize(path) if exists else None,
            "sha256": sha256_file(path) if exists else None,
        }
    return presence


def _is_int(value, allow_bool=False):
    return isinstance(value, int) and (allow_bool or not isinstance(value, bool))


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_hex(errors, label, value):
    if not isinstance(value, str) or not _HEX64.match(value):
        errors.append("%s must be a 64-char lowercase hex sha256" % label)


def _check_str(errors, label, value, nonempty=True):
    if not isinstance(value, str) or (nonempty and not value.strip()):
        errors.append("%s must be a non-empty string" % label)


def _check_str_list(errors, label, value, nonempty=False):
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        errors.append("%s must be a list of strings" % label)
        return
    if nonempty and not value:
        errors.append("%s must not be empty" % label)


def validate_record(record) -> list:
    errors = []
    if not isinstance(record, dict):
        return ["record.json must be a JSON object"]
    if "arm" in record or "arm_label" in record:
        errors.append("record.json must not contain an arm label")
    if record.get("schema_version") != SCHEMA_VERSION:
        errors.append("record.schema_version must be %d" % SCHEMA_VERSION)
    _check_str(errors, "record.run_id", record.get("run_id"))
    _check_str(errors, "record.task_id", record.get("task_id"))
    _check_str(errors, "record.created_at_utc", record.get("created_at_utc"))
    _check_str(errors, "record.seed_commit", record.get("seed_commit"))
    _check_hex(errors, "record.seed_tree_sha256", record.get("seed_tree_sha256"))

    prompt = record.get("prompt")
    if not isinstance(prompt, dict):
        errors.append("record.prompt must be an object")
    else:
        if prompt.get("path") != "prompt.txt":
            errors.append("record.prompt.path must be 'prompt.txt'")
        if not _is_int(prompt.get("chars")) or prompt.get("chars", 0) <= 0:
            errors.append("record.prompt.chars must be a positive integer")
        _check_hex(errors, "record.prompt.sha256", prompt.get("sha256"))
        for key in ("base_template", "task_prompt"):
            block = prompt.get(key)
            if not isinstance(block, dict):
                errors.append("record.prompt.%s must be an object" % key)
                continue
            _check_str(errors, "record.prompt.%s.path" % key, block.get("path"))
            _check_hex(errors, "record.prompt.%s.sha256" % key, block.get("sha256"))
        addendum = prompt.get("addendum")
        if not isinstance(addendum, dict):
            errors.append("record.prompt.addendum must be an object")
        else:
            kind = addendum.get("kind")
            if kind == "none":
                pass
            elif kind == "sham_file":
                _check_str(errors, "record.prompt.addendum.path", addendum.get("path"))
                _check_hex(errors, "record.prompt.addendum.sha256", addendum.get("sha256"))
            elif kind == "method_card":
                card = addendum.get("card")
                if not isinstance(card, dict):
                    errors.append("record.prompt.addendum.card must be an object")
                else:
                    _check_str(errors, "prompt.addendum.card.path", card.get("path"))
                    _check_str(errors, "prompt.addendum.card.method_id", card.get("method_id"))
                    _check_hex(errors, "prompt.addendum.card.sha256", card.get("sha256"))
                    _check_str(errors, "prompt.addendum.card.generator", card.get("generator"))
                    _check_hex(
                        errors,
                        "prompt.addendum.card.registry_card_sha256",
                        card.get("registry_card_sha256"),
                    )
                    _check_hex(
                        errors,
                        "prompt.addendum.card.registry_addendum_sha256",
                        card.get("registry_addendum_sha256"),
                    )
                    if card.get("registry_status") not in ("pinned", "stale"):
                        errors.append(
                            "prompt.addendum.card.registry_status must be 'pinned' or 'stale'"
                        )
                _check_hex(errors, "record.prompt.addendum.sha256", addendum.get("sha256"))
                if not _is_int(addendum.get("chars")) or addendum.get("chars", 0) <= 0:
                    errors.append("record.prompt.addendum.chars must be a positive integer")
            else:
                errors.append("record.prompt.addendum.kind is invalid: %r" % kind)

    config = record.get("config")
    if not isinstance(config, dict):
        errors.append("record.config must be an object")
    else:
        for key in ("runner", "claude_bin", "model_requested", "effort", "permission_mode"):
            _check_str(errors, "record.config.%s" % key, config.get(key))
        if "claude_version" in config and config["claude_version"] is not None:
            _check_str(errors, "record.config.claude_version", config["claude_version"])
        _check_str_list(errors, "record.config.tools_allowed", config.get("tools_allowed"), nonempty=True)
        _check_str_list(errors, "record.config.flags", config.get("flags"))
        if not _is_int(config.get("timeout_seconds")) or config.get("timeout_seconds", 0) <= 0:
            errors.append("record.config.timeout_seconds must be a positive integer")
        if not _is_number(config.get("max_budget_usd")) or config.get("max_budget_usd", 0) <= 0:
            errors.append("record.config.max_budget_usd must be a positive number")
        _check_str_list(errors, "record.config.child_env_keys", config.get("child_env_keys"), nonempty=True)
        if not isinstance(config.get("auth_token_present"), bool):
            errors.append("record.config.auth_token_present must be a boolean")
        if "config_file" in config and config["config_file"] is not None:
            _check_str(errors, "record.config.config_file", config["config_file"])
        iso = config.get("isolation")
        if not isinstance(iso, dict):
            errors.append("record.config.isolation must be an object")
        else:
            _check_str(errors, "record.config.isolation.mechanism", iso.get("mechanism"))
            _check_str_list(errors, "record.config.isolation.namespaces", iso.get("namespaces"), nonempty=True)
            _check_str(errors, "record.config.isolation.workspace_mount", iso.get("workspace_mount"))
            _check_str(errors, "record.config.isolation.network", iso.get("network"))

    isolation_block = record.get("isolation")
    if not isinstance(isolation_block, dict):
        errors.append("record.isolation must be an object")
    else:
        _check_str(errors, "record.isolation.mechanism", isolation_block.get("mechanism"))
        _check_str_list(errors, "record.isolation.namespaces", isolation_block.get("namespaces"), nonempty=True)
        _check_str(errors, "record.isolation.network", isolation_block.get("network"))
        _check_str_list(errors, "record.isolation.read_only_host_paths", isolation_block.get("read_only_host_paths"))
        _check_str_list(errors, "record.isolation.broker_errors", isolation_block.get("broker_errors"))

    environment = record.get("environment")
    if not isinstance(environment, dict):
        errors.append("record.environment must be an object")
    else:
        for key in ("platform", "python_version", "started_at_utc", "ended_at_utc"):
            _check_str(errors, "record.environment.%s" % key, environment.get(key))
        if not _is_int(environment.get("cpu_count")) or environment.get("cpu_count", 0) <= 0:
            errors.append("record.environment.cpu_count must be a positive integer")
        for key in ("loadavg_start", "loadavg_end"):
            value = environment.get(key)
            if not isinstance(value, list) or len(value) != 3 or not all(_is_number(item) for item in value):
                errors.append("record.environment.%s must be a list of 3 numbers" % key)

    timing = record.get("timing")
    if not isinstance(timing, dict):
        errors.append("record.timing must be an object")
    else:
        if not _is_number(timing.get("wall_seconds_measured")) or timing.get("wall_seconds_measured", -1) < 0:
            errors.append("record.timing.wall_seconds_measured must be a non-negative number")
        if not isinstance(timing.get("timed_out"), bool):
            errors.append("record.timing.timed_out must be a boolean")
        if "exit_code" not in timing or (
            timing.get("exit_code") is not None and not _is_int(timing.get("exit_code"))
        ):
            errors.append("record.timing.exit_code must be an integer or null")
        _check_str(errors, "record.timing.note", timing.get("note"))
        for key in ("cli_duration_ms", "cli_duration_api_ms"):
            value = timing.get(key)
            if value is not None and not _is_number(value):
                errors.append("record.timing.%s must be a number or null" % key)
        if timing.get("num_turns") is not None and not _is_int(timing.get("num_turns")):
            errors.append("record.timing.num_turns must be an integer or null")

    usage = record.get("usage")
    if not isinstance(usage, dict):
        errors.append("record.usage must be an object")
    else:
        if not isinstance(usage.get("reported"), dict):
            errors.append("record.usage.reported must be an object")
        value = usage.get("total_cost_usd_reported")
        if value is not None and not _is_number(value):
            errors.append("record.usage.total_cost_usd_reported must be a number or null")
        value = usage.get("model_usage_reported")
        if value is not None and not isinstance(value, dict):
            errors.append("record.usage.model_usage_reported must be an object or null")
        _check_str(errors, "record.usage.note", usage.get("note"))

    transcript = record.get("transcript")
    if not isinstance(transcript, dict):
        errors.append("record.transcript must be an object")
    else:
        if not _is_int(transcript.get("transcript_lines")) or transcript.get("transcript_lines", -1) < 0:
            errors.append("record.transcript.transcript_lines must be a non-negative integer")
        if not _is_int(transcript.get("parse_errors")) or transcript.get("parse_errors", -1) < 0:
            errors.append("record.transcript.parse_errors must be a non-negative integer")
        if not isinstance(transcript.get("result_event_present"), bool):
            errors.append("record.transcript.result_event_present must be a boolean")

    tool_calls = record.get("tool_calls")
    if not isinstance(tool_calls, dict):
        errors.append("record.tool_calls must be an object")
    else:
        if not isinstance(tool_calls.get("counts"), dict) or not all(
            isinstance(key, str) and _is_int(value) and value >= 0
            for key, value in tool_calls.get("counts", {}).items()
        ):
            errors.append("record.tool_calls.counts must map tool names to non-negative integers")
        if not isinstance(tool_calls.get("bash_commands"), list):
            errors.append("record.tool_calls.bash_commands must be a list")
        if not isinstance(tool_calls.get("file_edits"), list):
            errors.append("record.tool_calls.file_edits must be a list")

    metrics = record.get("process_metrics")
    if not isinstance(metrics, dict):
        errors.append("record.process_metrics must be an object")
    else:
        score = metrics.get("verification_behavior_score_0_1_2")
        if score not in (0, 1, 2) or isinstance(score, bool):
            errors.append("record.process_metrics.verification_behavior_score_0_1_2 must be 0, 1, or 2")
        for key in (
            "verification_command_count",
            "test_runner_command_count",
            "check_script_or_inline_count",
        ):
            if not _is_int(metrics.get(key)) or metrics.get(key, -1) < 0:
                errors.append("record.process_metrics.%s must be a non-negative integer" % key)
        for key in (
            "verification_after_last_source_edit",
            "wrote_or_edited_tests",
            "observed_verification_failure",
            "edited_any_after_failure",
            "edited_source_after_failure",
            "edited_tests_after_failure",
            "verified_after_failure_fix",
        ):
            if not isinstance(metrics.get(key), bool):
                errors.append("record.process_metrics.%s must be a boolean" % key)
        _check_str(errors, "record.process_metrics.heuristics_note", metrics.get("heuristics_note"))
        if not isinstance(metrics.get("verification_commands"), list):
            errors.append("record.process_metrics.verification_commands must be a list")

    git_block = record.get("git")
    if not isinstance(git_block, dict) or not isinstance(git_block.get("capture"), dict):
        errors.append("record.git.capture must be an object")

    grader = record.get("grader")
    if not isinstance(grader, dict):
        errors.append("record.grader must be an object")
    else:
        _check_str_list(errors, "record.grader.command", grader.get("command"), nonempty=True)
        if not isinstance(grader.get("stdout"), str):
            errors.append("record.grader.stdout must be a string")
        if not isinstance(grader.get("stderr_excerpt"), str):
            errors.append("record.grader.stderr_excerpt must be a string")
        _check_str(errors, "record.grader.verdict_path", grader.get("verdict_path"))
        if "returncode" not in grader or (
            grader.get("returncode") is not None and not _is_int(grader.get("returncode"))
        ):
            errors.append("record.grader.returncode must be an integer or null")

    if "ui_capture" in record:
        capture = record["ui_capture"]
        if not isinstance(capture, dict):
            errors.append("record.ui_capture must be an object")
        else:
            if not isinstance(capture.get("configured"), bool):
                errors.append("record.ui_capture.configured must be a boolean")
            if not isinstance(capture.get("files"), list) or not all(
                isinstance(item, str) for item in capture.get("files", [])
            ):
                errors.append("record.ui_capture.files must be a list of strings")
            if capture.get("returncode") is not None and not _is_int(capture.get("returncode")):
                errors.append("record.ui_capture.returncode must be an integer or null")
            if not isinstance(capture.get("timed_out"), bool):
                errors.append("record.ui_capture.timed_out must be a boolean")

    artifacts = record.get("artifacts")
    if not isinstance(artifacts, dict):
        errors.append("record.artifacts must be an object")
    else:
        missing_keys = [name for name in RECORDED_ARTIFACTS if name not in artifacts]
        if missing_keys:
            errors.append("record.artifacts missing entries: %s" % ", ".join(missing_keys))
        extra_keys = sorted(set(artifacts) - set(RECORDED_ARTIFACTS))
        if extra_keys:
            errors.append("record.artifacts has unknown entries: %s" % ", ".join(extra_keys))
        for name in RECORDED_ARTIFACTS:
            entry = artifacts.get(name)
            if not isinstance(entry, dict):
                continue
            if entry.get("path") != name:
                errors.append("record.artifacts.%s.path must be %r" % (name, name))
            if not isinstance(entry.get("exists"), bool):
                errors.append("record.artifacts.%s.exists must be a boolean" % name)
            if entry.get("exists"):
                if not _is_int(entry.get("bytes")) or entry.get("bytes", -1) < 0:
                    errors.append("record.artifacts.%s.bytes must be a non-negative integer" % name)
                _check_hex(errors, "record.artifacts.%s.sha256" % name, entry.get("sha256"))
    return errors


def validate_verdict(verdict) -> list:
    errors = []
    if not isinstance(verdict, dict):
        return ["verdict.json must be a JSON object"]
    if "arm" in verdict or "arm_label" in verdict:
        errors.append("verdict.json must not contain an arm label")
    if verdict.get("schema_version") != SCHEMA_VERSION:
        errors.append("verdict.schema_version must be %d" % SCHEMA_VERSION)
    _check_str(errors, "verdict.grader_version", verdict.get("grader_version"))
    _check_str(errors, "verdict.run_id", verdict.get("run_id"))
    _check_str(errors, "verdict.graded_at_utc", verdict.get("graded_at_utc"))
    value = verdict.get("verdict")
    if value not in VERDICTS:
        errors.append("verdict.verdict must be one of %s" % (", ".join(VERDICTS),))
    reasons = verdict.get("reasons")
    if not isinstance(reasons, list) or not all(isinstance(item, str) for item in reasons):
        errors.append("verdict.reasons must be a list of strings")
    elif value == "INCONCLUSIVE" and not reasons:
        errors.append("INCONCLUSIVE verdict requires at least one reason")
    checks = verdict.get("checks")
    if not isinstance(checks, dict):
        errors.append("verdict.checks must be an object")
    else:
        for key, check in checks.items():
            if not isinstance(check, dict) or not isinstance(check.get("pass"), bool):
                errors.append("verdict.checks.%s must be an object with boolean pass" % key)
        if value in ("VERIFIED", "NOT VERIFIED"):
            for key in _DETERMINATE_CHECK_KEYS:
                if key not in checks:
                    errors.append("determinate verdict missing checks.%s" % key)
    rubric = verdict.get("rubric")
    if not isinstance(rubric, dict):
        errors.append("verdict.rubric must be an object")
    else:
        for key in (
            "correctness_hidden_acceptance",
            "regression_safety_existing_tests_and_intact_files",
            "change_present",
        ):
            if key in rubric and rubric[key] not in (0, 1):
                errors.append("verdict.rubric.%s must be 0 or 1" % key)
    if verdict.get("task_id") is not None:
        _check_str(errors, "verdict.task_id", verdict.get("task_id"))
    return errors


def validate_artifacts_dir(artifacts_dir: str, run_id: str = None) -> list:
    errors = []
    artifacts_dir = os.path.abspath(artifacts_dir)
    if not os.path.isdir(artifacts_dir):
        return ["artifacts directory does not exist: %s" % artifacts_dir]
    for name in REQUIRED_ARTIFACTS:
        path = os.path.join(artifacts_dir, name)
        if not os.path.isfile(path):
            errors.append("required artifact missing: %s" % name)
    record = None
    verdict = None
    record_path = os.path.join(artifacts_dir, "record.json")
    if os.path.isfile(record_path):
        try:
            with open(record_path, "r", encoding="utf-8") as handle:
                record = json.load(handle)
        except (OSError, ValueError) as exc:
            errors.append("record.json is not valid JSON: %s" % exc)
    verdict_path = os.path.join(artifacts_dir, "verdict.json")
    if os.path.isfile(verdict_path):
        try:
            with open(verdict_path, "r", encoding="utf-8") as handle:
                verdict = json.load(handle)
        except (OSError, ValueError) as exc:
            errors.append("verdict.json is not valid JSON: %s" % exc)
    if record is not None:
        errors.extend(validate_record(record))
    if verdict is not None:
        errors.extend(validate_verdict(verdict))
    if isinstance(record, dict) and isinstance(verdict, dict):
        if record.get("run_id") != verdict.get("run_id"):
            errors.append("record.run_id and verdict.run_id differ")
        if record.get("task_id") != verdict.get("task_id"):
            errors.append("record.task_id and verdict.task_id differ")
        expected_run_id = run_id
        if expected_run_id is None and os.path.basename(artifacts_dir) == "artifacts":
            expected_run_id = os.path.basename(os.path.dirname(artifacts_dir))
        if expected_run_id is not None and record.get("run_id") != expected_run_id:
            errors.append(
                "record.run_id %r does not match run directory %r"
                % (record.get("run_id"), expected_run_id)
            )
    if run_id is not None and isinstance(record, dict) and record.get("run_id") != run_id:
        errors.append("record.run_id %r does not match --run-id %r" % (record.get("run_id"), run_id))

    prompt_path = os.path.join(artifacts_dir, "prompt.txt")
    if isinstance(record, dict) and os.path.isfile(prompt_path):
        prompt_block = record.get("prompt") or {}
        try:
            raw = open(prompt_path, "rb").read()
            text = raw.decode("utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append("prompt.txt unreadable: %s" % exc)
        else:
            if sha256_bytes(raw) != prompt_block.get("sha256"):
                errors.append("prompt.txt sha256 does not match record.prompt.sha256")
            if isinstance(prompt_block.get("chars"), int) and len(text) != prompt_block.get("chars"):
                errors.append("prompt.txt length does not match record.prompt.chars")

    if isinstance(record, dict) and isinstance(record.get("artifacts"), dict):
        for name in RECORDED_ARTIFACTS:
            entry = record["artifacts"].get(name)
            if not isinstance(entry, dict):
                continue
            path = os.path.join(artifacts_dir, name)
            exists = os.path.isfile(path)
            if entry.get("exists") != exists:
                errors.append("record.artifacts.%s.exists=%r but file exists=%r" % (name, entry.get("exists"), exists))
            if exists:
                if entry.get("bytes") != os.path.getsize(path):
                    errors.append("record.artifacts.%s.bytes does not match file size" % name)
                if entry.get("sha256") != sha256_file(path):
                    errors.append("record.artifacts.%s.sha256 does not match file content" % name)
    if isinstance(record, dict) and isinstance(record.get("ui_capture"), dict):
        for relative in record["ui_capture"].get("files", []):
            if not isinstance(relative, str):
                continue
            target = os.path.join(artifacts_dir, relative)
            if not os.path.isfile(target):
                errors.append("ui_capture file missing: %s" % relative)
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    validate = sub.add_parser("validate")
    validate.add_argument("--run-dir", default=None)
    validate.add_argument("--artifacts-dir", default=None)
    validate.add_argument("--run-id", default=None)
    args = parser.parse_args(argv)
    artifacts_dir = args.artifacts_dir
    if args.run_dir:
        artifacts_dir = os.path.join(args.run_dir, "artifacts")
    if not artifacts_dir:
        print("--run-dir or --artifacts-dir is required", file=sys.stderr)
        return 2
    errors = validate_artifacts_dir(artifacts_dir, args.run_id)
    print(
        json.dumps(
            {
                "artifacts_dir": os.path.abspath(artifacts_dir),
                "valid": not errors,
                "errors": errors,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
