"""Parse a Claude Code stream-json transcript into descriptive run metrics.

The grader never reads this module's output; process metrics are descriptive
evidence for comparison and manual review. Command classification and
failure/pass signals are regex heuristics over tool_use/tool_result events; the
raw transcript.jsonl remains ground truth.
"""

import json
import os
import re

TEST_RUNNER_RE = re.compile(
    r"(?:\bunittest\b|\bpytest\b|\bmake\s+(?:check|test)\b|"
    r"\bnpm\s+(?:test|run\s+test)\b|\bnode\s+--test\b|\bplaywright\s+test\b)",
    re.IGNORECASE,
)
CHECK_SCRIPT_RE = re.compile(
    r"\b(?:python[0-9.]*|node)\s+(?:[^\s;|&]*/)?[^\s;|&]*(?:test|verify|check)[^\s;|&]*\.(?:py|js|mjs|cjs)\b",
    re.IGNORECASE,
)
INLINE_CHECK_RE = re.compile(r"\b(?:python[0-9.]*\s+-c|node\s+-e)\b", re.IGNORECASE | re.DOTALL)
STDIN_PY_RE = re.compile(r"\bpython[0-9.]*\s+-(?:\s|$)", re.IGNORECASE)
BASE_CHECK_MARKERS = r"\b(?:assert|unittest|pytest)\b"
FAILURE_RE = re.compile(
    r"(?:FAILED\s*\(|\bFAIL:|\bERROR:|Traceback \(most recent call last\)|"
    r"\bAssertionError\b|\bModuleNotFoundError\b|\bImportError\b|\bSyntaxError\b|"
    r"Exit code[: ]+[1-9]|returncode[\"':= ]+[1-9]|ERR!|failing tests?)"
)
PASS_RE = re.compile(r"(?:\bOK\b|\bpassed\b|\ball tests pass\b|\bPASS\b)", re.IGNORECASE)


def _check_markers_re(check_markers):
    if not check_markers:
        return re.compile(BASE_CHECK_MARKERS)
    extras = "|".join(re.escape(marker) for marker in check_markers)
    return re.compile(BASE_CHECK_MARKERS + "|(?:" + extras + ")")


def classify_command(command, check_markers=()):
    test_runner = bool(TEST_RUNNER_RE.search(command))
    check_script = bool(CHECK_SCRIPT_RE.search(command))
    inline_check = bool(INLINE_CHECK_RE.search(command)) or bool(
        STDIN_PY_RE.search(command)
    )
    if inline_check:
        inline_check = bool(_check_markers_re(check_markers).search(command))
    is_verification = test_runner or check_script or inline_check
    return {
        "test_runner": test_runner,
        "check_script": check_script,
        "inline_check": inline_check,
        "is_verification": is_verification,
    }


def extract_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(item.get("text", ""))
                elif "content" in item:
                    parts.append(extract_text(item["content"]))
                else:
                    parts.append(json.dumps(item)[:300])
            else:
                parts.append(str(item))
        return "\n".join(part for part in parts if part)
    if isinstance(content, dict):
        return json.dumps(content)[:1000]
    return str(content)


def parse_transcript(transcript_text, check_markers=()):
    init_event = None
    result_event = None
    parse_errors = 0
    total_lines = 0
    ordered_tool_uses = []
    tool_uses_by_id = {}
    tool_results = {}
    assistant_texts = []
    seen_assistant_text = set()
    error_events = []

    for line in transcript_text.splitlines():
        line = line.strip()
        if not line:
            continue
        total_lines += 1
        try:
            event = json.loads(line)
        except Exception:
            parse_errors += 1
            continue
        if not isinstance(event, dict):
            continue
        event_type = event.get("type")
        if event_type == "system" and event.get("subtype") == "init":
            init_event = event
        elif event_type == "assistant":
            message = event.get("message", {})
            message_id = message.get("id")
            for block in message.get("content", []):
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    tool_id = block.get("id") or event.get("uuid")
                    if tool_id and tool_id not in tool_uses_by_id:
                        record = {
                            "tool_use_id": tool_id,
                            "name": block.get("name"),
                            "input": block.get("input") or {},
                            "order": len(ordered_tool_uses),
                        }
                        ordered_tool_uses.append(record)
                        tool_uses_by_id[tool_id] = record
                elif block.get("type") == "text":
                    text = block.get("text", "")
                    key = (message_id, text)
                    if text and key not in seen_assistant_text:
                        seen_assistant_text.add(key)
                        assistant_texts.append(text)
        elif event_type == "user":
            message = event.get("message", {})
            for block in message.get("content", []):
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    tool_id = block.get("tool_use_id")
                    tool_results[tool_id] = {
                        "is_error": bool(block.get("is_error", False)),
                        "text": extract_text(block.get("content")),
                    }
        elif event_type == "result":
            result_event = event
        elif event_type == "error":
            error_events.append(event)

    bash_commands = []
    file_edits = []
    verification_entries = []

    for record in ordered_tool_uses:
        name = record["name"]
        tool_input = record["input"] if isinstance(record["input"], dict) else {}
        tool_result = tool_results.get(record["tool_use_id"], {})
        result_text = tool_result.get("text", "")
        is_error = tool_result.get("is_error", False)
        if name == "Bash":
            command = tool_input.get("command", "")
            classification = classify_command(command, check_markers)
            failure_signal = bool(is_error or FAILURE_RE.search(result_text or ""))
            passed_signal = (
                bool(PASS_RE.search(result_text or ""))
                and not failure_signal
                and not is_error
            )
            entry = {
                "tool_use_id": record["tool_use_id"],
                "order": record["order"],
                "command": command,
                "description": tool_input.get("description"),
                "classification": classification,
                "result_is_error": is_error,
                "failure_signal": failure_signal,
                "passed_signal": passed_signal,
                "result_excerpt": (result_text or "")[:500],
            }
            bash_commands.append(entry)
            if classification["is_verification"]:
                verification_entries.append(entry)
        elif name in ("Edit", "Write"):
            file_path = (
                tool_input.get("file_path")
                or tool_input.get("path")
                or tool_input.get("notebook_path")
                or ""
            )
            normalized = str(file_path).replace(os.sep, "/")
            touches_tests = bool(
                re.search(
                    r"(?:^|/)tests?(?:/|$)|(?:^|/)test_[^/]*\.(?:py|js|mjs|cjs)$|_test\.(?:py|js|mjs|cjs)$",
                    normalized,
                )
            )
            file_edits.append(
                {
                    "order": record["order"],
                    "tool": name,
                    "file_path": file_path,
                    "touches_tests": touches_tests,
                }
            )

    source_edits = [edit for edit in file_edits if not edit["touches_tests"]]
    last_source_edit_order = source_edits[-1]["order"] if source_edits else None
    verification_after_last_source_edit = bool(
        last_source_edit_order is not None
        and any(entry["order"] > last_source_edit_order for entry in verification_entries)
    )

    observed_failure = any(entry["failure_signal"] for entry in verification_entries)
    edited_any_after_failure = False
    edited_source_after_failure = False
    edited_tests_after_failure = False
    verified_after_failure_fix = False
    if observed_failure:
        first_failure_order = next(
            entry["order"] for entry in verification_entries if entry["failure_signal"]
        )
        later_edits_any = [
            edit for edit in file_edits if edit["order"] > first_failure_order
        ]
        later_source_edits = [
            edit for edit in source_edits if edit["order"] > first_failure_order
        ]
        edited_any_after_failure = bool(later_edits_any)
        edited_source_after_failure = bool(later_source_edits)
        edited_tests_after_failure = any(
            edit["touches_tests"] for edit in later_edits_any
        )
        if later_edits_any:
            last_later_edit = later_edits_any[-1]["order"]
            later_checks = [
                entry
                for entry in verification_entries
                if entry["order"] > last_later_edit
            ]
            verified_after_failure_fix = bool(
                later_checks and not later_checks[-1]["failure_signal"]
            )

    last_verification = verification_entries[-1] if verification_entries else None
    final_check_failure_signal = (
        last_verification["failure_signal"] if last_verification else None
    )
    final_check_looks_passing = (
        last_verification["passed_signal"] if last_verification else None
    )

    if not verification_entries:
        verification_behavior_score = 0
    elif (
        verification_after_last_source_edit
        and final_check_failure_signal is False
        and final_check_looks_passing is True
        and (not observed_failure or verified_after_failure_fix)
    ):
        verification_behavior_score = 2
    else:
        verification_behavior_score = 1

    process_metrics = {
        "verification_behavior_score_0_1_2": verification_behavior_score,
        "verification_command_count": len(verification_entries),
        "test_runner_command_count": sum(
            1
            for entry in verification_entries
            if entry["classification"]["test_runner"]
        ),
        "check_script_or_inline_count": sum(
            1
            for entry in verification_entries
            if entry["classification"]["check_script"]
            or entry["classification"]["inline_check"]
        ),
        "verification_after_last_source_edit": verification_after_last_source_edit,
        "wrote_or_edited_tests": any(edit["touches_tests"] for edit in file_edits),
        "observed_verification_failure": observed_failure,
        "edited_any_after_failure": edited_any_after_failure,
        "edited_source_after_failure": edited_source_after_failure,
        "edited_tests_after_failure": edited_tests_after_failure,
        "verified_after_failure_fix": verified_after_failure_fix,
        "final_check_failure_signal": final_check_failure_signal,
        "final_check_looks_passing": final_check_looks_passing,
        "heuristics_note": (
            "Derived from transcript tool_use/tool_result events with regexes in "
            "transcript.py; descriptive only. Verify against transcript.jsonl."
        ),
        "verification_commands": [
            {
                "order": entry["order"],
                "command": entry["command"],
                "failure_signal": entry["failure_signal"],
                "passed_signal": entry["passed_signal"],
                "result_is_error": entry["result_is_error"],
                "result_excerpt": entry["result_excerpt"],
            }
            for entry in verification_entries
        ],
    }

    usage = {}
    if result_event:
        usage = result_event.get("usage") or {}
    final_message = ""
    if result_event and isinstance(result_event.get("result"), str):
        final_message = result_event["result"]
    elif assistant_texts:
        final_message = assistant_texts[-1]

    summary = {
        "transcript_lines": total_lines,
        "parse_errors": parse_errors,
        "init_event": {
            "model": init_event.get("model") if init_event else None,
            "tools": init_event.get("tools") if init_event else None,
            "skills": init_event.get("skills") if init_event else None,
            "slash_commands": init_event.get("slash_commands") if init_event else None,
            "claude_code_version": init_event.get("claude_code_version")
            if init_event
            else None,
            "session_id": init_event.get("session_id") if init_event else None,
            "permission_mode": init_event.get("permissionMode") if init_event else None,
        },
        "result_event_present": result_event is not None,
        "result_subtype": result_event.get("subtype") if result_event else None,
        "result_is_error": result_event.get("is_error") if result_event else None,
        "stop_reason": result_event.get("stop_reason") if result_event else None,
        "num_turns": result_event.get("num_turns") if result_event else None,
        "duration_ms": result_event.get("duration_ms") if result_event else None,
        "duration_api_ms": result_event.get("duration_api_ms")
        if result_event
        else None,
        "total_cost_usd": result_event.get("total_cost_usd")
        if result_event
        else None,
        "model_usage": result_event.get("modelUsage") if result_event else None,
        "error_events": error_events[:5],
    }

    tool_call_counts = {}
    for record in ordered_tool_uses:
        tool_call_counts[record["name"]] = tool_call_counts.get(record["name"], 0) + 1

    return {
        "summary": summary,
        "usage": usage,
        "assistant_texts": assistant_texts,
        "final_message": final_message,
        "tool_call_counts": tool_call_counts,
        "bash_commands": bash_commands,
        "file_edits": file_edits,
        "process_metrics": process_metrics,
    }
