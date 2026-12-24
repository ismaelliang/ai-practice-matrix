#!/usr/bin/env python3
"""Run one arm on one task sandbox, collect artifacts and grade it.

The arm is never written into the sandbox, the run directory path, record.json
or verdict.json. The run_id -> arm mapping is appended to <runs-dir>/arm-map.json
only after the agent has exited and grading has completed.

Usage:
    python3 trials/harness/run_trial.py --run-id run-01 --arm baseline \
        --task trials/tasks/semver-01 --runs-dir /tmp/trial-runs
    python3 trials/harness/run_trial.py --run-id run-02 --arm method \
        --task trials/tasks/semver-01 --runs-dir /tmp/trial-runs \
        --config trials/harness/config.json
"""

import argparse
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HARNESS_DIR))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import isolation  # noqa: E402
import prompt_registry  # noqa: E402
import schema  # noqa: E402
import task as task_module  # noqa: E402
import transcript as transcript_module  # noqa: E402

DEFAULT_CLAUDE_BIN = (
    "/home/lyc/.nvm/versions/node/v22.24.0/lib/node_modules/"
    "@anthropic-ai/claude-code/bin/claude.exe"
)
DEFAULT_CONFIG = {
    "runner": "claude-code-cli-headless",
    "model": "deepseek-flash",
    "effort": "high",
    "tools": ["Bash", "Edit", "Read", "Write"],
    "timeout_seconds": 240,
    "max_budget_usd": 2.0,
    "permission_mode": "bypassPermissions",
    "flags": [
        "--safe-mode",
        "--disable-slash-commands",
        "--no-session-persistence",
        "--strict-mcp-config",
    ],
    "claude_bin": None,
}
_CONFIG_KEYS = set(DEFAULT_CONFIG) | {"config_file"}
_ARM_TOKENS = ("baseline", "method", "sham", "control", "treatment")
_RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_config_file(path: str) -> dict:
    if not path:
        return {}
    if not os.path.isfile(path):
        raise ValueError("config file not found: %s" % path)
    with open(path, "r", encoding="utf-8") as handle:
        raw = handle.read()
    try:
        data = json.loads(raw)
    except ValueError:
        try:
            import yaml

            data = yaml.safe_load(raw)
        except Exception as exc:
            raise ValueError("failed to parse config %s: %s" % (path, exc))
    if not isinstance(data, dict):
        raise ValueError("config file must contain an object")
    unknown = sorted(set(data) - _CONFIG_KEYS)
    if unknown:
        raise ValueError("unknown config keys: %s" % ", ".join(unknown))
    return data


def resolve_config(args) -> dict:
    config = dict(DEFAULT_CONFIG)
    config["flags"] = list(DEFAULT_CONFIG["flags"])
    config["tools"] = list(DEFAULT_CONFIG["tools"])
    config["config_file"] = None
    if args.config:
        file_config = _load_config_file(args.config)
        config["config_file"] = os.path.abspath(args.config)
        for key, value in file_config.items():
            if key in ("tools", "flags"):
                if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
                    raise ValueError("config.%s must be a list of non-empty strings" % key)
                config[key] = list(value)
            else:
                config[key] = value
    if args.model is not None:
        config["model"] = args.model
    if args.effort is not None:
        config["effort"] = args.effort
    if args.tools is not None:
        tools = [item.strip() for item in args.tools.split(",") if item.strip()]
        if not tools:
            raise ValueError("--tools must name at least one tool")
        config["tools"] = tools
    if args.timeout is not None:
        config["timeout_seconds"] = args.timeout
    if args.max_budget_usd is not None:
        config["max_budget_usd"] = args.max_budget_usd
    if args.claude_bin is not None:
        config["claude_bin"] = args.claude_bin
    if not isinstance(config["model"], str) or not config["model"].strip():
        raise ValueError("model must be a non-empty string")
    if not isinstance(config["effort"], str) or not config["effort"].strip():
        raise ValueError("effort must be a non-empty string")
    try:
        config["timeout_seconds"] = int(config["timeout_seconds"])
        config["max_budget_usd"] = float(config["max_budget_usd"])
    except (TypeError, ValueError):
        raise ValueError("timeout_seconds and max_budget_usd must be numeric")
    if config["timeout_seconds"] <= 0 or config["max_budget_usd"] <= 0:
        raise ValueError("timeout_seconds and max_budget_usd must be positive")
    return config


def validate_run_id(run_id: str):
    if not isinstance(run_id, str) or not _RUN_ID_RE.match(run_id):
        raise ValueError(
            "run-id must match %s (neutral id such as run-01)" % _RUN_ID_RE.pattern
        )
    lowered = run_id.lower()
    for token in _ARM_TOKENS:
        if token in lowered:
            raise ValueError(
                "run-id must be neutral and must not contain arm token %r: %r" % (token, run_id)
            )


def resolve_claude_bin(config: dict) -> str:
    candidate = (
        config.get("claude_bin")
        or os.environ.get("CLAUDE_CODE_EXECPATH")
        or DEFAULT_CLAUDE_BIN
    )
    if not os.path.isfile(candidate):
        found = shutil.which("claude")
        if found:
            candidate = found
    return candidate


def build_child_env() -> dict:
    """Minimal child environment: no Orca/Claude parent session variables."""
    keys = ["PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "TERM"]
    env = {key: os.environ[key] for key in keys if os.environ.get(key)}
    env.setdefault("HOME", os.path.expanduser("~"))
    env.setdefault("LANG", "C.UTF-8")
    env.setdefault("LC_ALL", "C.UTF-8")
    env["TERM"] = "dumb"
    env["NO_COLOR"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
    provider_keys = ["ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY"]
    for key in provider_keys:
        if os.environ.get(key):
            env[key] = os.environ[key]
    missing = [key for key in provider_keys[:2] if key not in env]
    if missing:
        settings_path = os.path.expanduser("~/.claude/settings.json")
        if os.path.isfile(settings_path):
            try:
                with open(settings_path, "r", encoding="utf-8") as handle:
                    settings_env = json.load(handle).get("env", {})
                for key in provider_keys:
                    if key not in env and settings_env.get(key):
                        env[key] = settings_env[key]
            except Exception:
                pass
    return env


def sandbox_env(base_env: dict) -> dict:
    env = dict(base_env)
    env["HOME"] = "/home/agent"
    env["USER"] = "agent"
    env["LOGNAME"] = "agent"
    env["TMPDIR"] = "/tmp"
    paths = ["/usr/local/bin", "/usr/bin", "/bin"]
    node_bin = "/home/lyc/.nvm/versions/node/v22.24.0/bin"
    if os.path.isdir(node_bin):
        paths.append(node_bin)
    env["PATH"] = ":".join(paths)
    return env


def tree_hash(root: str) -> str:
    import grade

    manifest = grade.tree_manifest(root)
    digest = hashlib.sha256()
    for path in sorted(manifest):
        digest.update(("%s\0%s\n" % (path, manifest[path])).encode("utf-8"))
    return digest.hexdigest()


def prepare_sandbox(seed_dir: str, sandbox_dir: str) -> dict:
    """Copy the seed and pin it in git; returns seed_commit and seed_tree_sha256."""
    shutil.copytree(seed_dir, sandbox_dir, symlinks=True)
    seed_tree = tree_hash(seed_dir)
    seed_has_git = os.path.isdir(os.path.join(seed_dir, ".git"))
    clean_git_env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": tempfile.gettempdir(),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
    }
    if seed_has_git:
        commit = subprocess.run(
            ["git", "-C", seed_dir, "rev-parse", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=clean_git_env,
        )
        seed_commit = commit.stdout.strip() if commit.returncode == 0 else ""
        if seed_commit:
            subprocess.run(
                ["git", "-C", sandbox_dir, "reset", "--hard", seed_commit],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=clean_git_env,
            )
            subprocess.run(
                ["git", "-C", sandbox_dir, "clean", "-fdx"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=clean_git_env,
            )
    else:
        commit_env = dict(clean_git_env)
        commit_env.update(
            {
                "GIT_AUTHOR_NAME": "trial-seed",
                "GIT_AUTHOR_EMAIL": "seed@example.invalid",
                "GIT_COMMITTER_NAME": "trial-seed",
                "GIT_COMMITTER_EMAIL": "seed@example.invalid",
                "GIT_AUTHOR_DATE": "2000-01-01T00:00:00 +0000",
                "GIT_COMMITTER_DATE": "2000-01-01T00:00:00 +0000",
            }
        )
        subprocess.run(
            ["git", "-C", sandbox_dir, "init", "-q"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=commit_env,
        )
        subprocess.run(
            ["git", "-C", sandbox_dir, "add", "-A"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=commit_env,
        )
        subprocess.run(
            ["git", "-C", sandbox_dir, "commit", "-q", "-m", "seed"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=commit_env,
        )
        rev = subprocess.run(
            ["git", "-C", sandbox_dir, "rev-parse", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=commit_env,
        )
        seed_commit = rev.stdout.strip() if rev.returncode == 0 else ""
    return {"seed_commit": seed_commit, "seed_tree_sha256": seed_tree}


def git_capture(sandbox: str, seed_commit: str, artifacts_dir: str) -> dict:
    logs = {}
    home = tempfile.mkdtemp(prefix="trial-git-home-")
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": home,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "LC_ALL": "C.UTF-8",
    }
    base = [
        "git",
        "--no-pager",
        "-C",
        sandbox,
        "-c",
        "core.hooksPath=/dev/null",
        "-c",
        "core.fsmonitor=false",
        "-c",
        "core.attributesFile=/dev/null",
        "-c",
        "diff.external=",
    ]

    def run_git(arguments):
        try:
            completed = subprocess.run(
                base + arguments,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                errors="replace",
                timeout=30,
                env=env,
            )
            return {
                "returncode": completed.returncode,
                "stdout": completed.stdout,
                "stderr": completed.stderr,
            }
        except Exception as exc:
            return {"returncode": None, "stdout": "", "stderr": str(exc)}

    try:
        status = run_git(["status", "--porcelain=v1"])
        with open(os.path.join(artifacts_dir, "git-status.txt"), "w", encoding="utf-8") as handle:
            handle.write(status["stdout"])
            if status["stderr"]:
                handle.write("\n--- stderr ---\n" + status["stderr"])
        logs["git-status.txt"] = status["returncode"]

        git_log = run_git(["log", "--oneline", "--decorate", "-n", "20"])
        with open(os.path.join(artifacts_dir, "git-log.txt"), "w", encoding="utf-8") as handle:
            handle.write(git_log["stdout"])
            if git_log["stderr"]:
                handle.write("\n--- stderr ---\n" + git_log["stderr"])
        logs["git-log.txt"] = git_log["returncode"]

        untracked = run_git(["ls-files", "--others", "--exclude-standard"])
        with open(
            os.path.join(artifacts_dir, "untracked-files.txt"), "w", encoding="utf-8"
        ) as handle:
            handle.write(untracked["stdout"])
            if untracked["stderr"]:
                handle.write("\n--- stderr ---\n" + untracked["stderr"])

        run_git(["add", "-A", "-N"])
        diff = run_git(["diff", seed_commit])
        with open(os.path.join(artifacts_dir, "git-diff.patch"), "w", encoding="utf-8") as handle:
            handle.write(diff["stdout"])
            if diff["returncode"] not in (0, None):
                handle.write("\n--- stderr ---\n" + diff["stderr"])
        logs["git-diff.patch"] = diff["returncode"]

        diff_stat = run_git(["diff", "--stat", seed_commit])
        with open(
            os.path.join(artifacts_dir, "git-diff-stat.txt"), "w", encoding="utf-8"
        ) as handle:
            handle.write(diff_stat["stdout"])
        logs["git-diff-stat.stdout"] = diff_stat["stdout"].strip()
    finally:
        shutil.rmtree(home, ignore_errors=True)
    return logs


def run_capture_hook(task: task_module.TaskConfig, sandbox: str, artifacts_dir: str) -> dict:
    capture = {
        "configured": False,
        "command": None,
        "returncode": None,
        "timed_out": False,
        "files": [],
        "log": None,
    }
    if not task.capture_command:
        return capture
    capture_dir = os.path.join(artifacts_dir, "ui")
    os.makedirs(capture_dir, exist_ok=True)
    home = tempfile.mkdtemp(prefix="trial-capture-home-")
    try:
        mapping = {
            "python": sys.executable,
            "sandbox": sandbox,
            "capture_dir": capture_dir,
            "task": task.task_dir,
            "repo": REPO_ROOT,
        }
        command = []
        for token in task.capture_command:
            text = token
            for key, value in mapping.items():
                text = text.replace("{" + key + "}", value)
            command.append(text)
        env = {
            "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
            "HOME": home,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "TRIAL_CAPTURE_DIR": capture_dir,
            "TRIAL_SANDBOX_DIR": sandbox,
            "TRIAL_TASK_DIR": task.task_dir,
        }
        env.update(task.env)
        started = time.monotonic()
        timed_out = False
        try:
            completed = subprocess.run(
                command,
                cwd=sandbox,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                timeout=task.capture_timeout_seconds,
            )
            output = completed.stdout or ""
            returncode = completed.returncode
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            output = exc.stdout or ""
            if isinstance(output, bytes):
                output = output.decode("utf-8", errors="replace")
            returncode = None
        except OSError as exc:
            output = "failed to launch capture command: %s\n" % exc
            returncode = None
        duration_ms = int((time.monotonic() - started) * 1000)
        log_path = os.path.join(artifacts_dir, "ui-capture.log")
        with open(log_path, "w", encoding="utf-8") as handle:
            handle.write("$ " + " ".join(command) + "\n")
            handle.write("returncode: {}\n".format(returncode))
            handle.write("timed_out: {}\n".format(timed_out))
            handle.write("duration_ms: {}\n".format(duration_ms))
            handle.write("--- output ---\n")
            handle.write(output)
        files = []
        for directory, _dirnames, filenames in os.walk(capture_dir):
            for filename in sorted(filenames):
                path = os.path.join(directory, filename)
                relative = os.path.relpath(path, artifacts_dir).replace(os.sep, "/")
                files.append(relative)
        capture = {
            "configured": True,
            "command": command,
            "returncode": returncode,
            "timed_out": timed_out,
            "files": sorted(files),
            "log": "ui-capture.log",
        }
    finally:
        shutil.rmtree(home, ignore_errors=True)
    return capture


def write_arm_map(runs_dir: str, run_id: str, arm: str, task_id: str):
    path = os.path.join(runs_dir, "arm-map.json")
    runs = {}
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as handle:
                existing = json.load(handle)
            if isinstance(existing, dict) and isinstance(existing.get("runs"), dict):
                runs = dict(existing["runs"])
            elif isinstance(existing, dict):
                runs = {
                    key: value
                    for key, value in existing.items()
                    if isinstance(value, dict) and "arm" in value
                }
        except Exception:
            runs = {}
    runs[run_id] = {
        "arm": arm,
        "task_id": task_id,
        "sealed_at_utc": utc_now(),
    }
    payload = {
        "schema_version": 1,
        "sealed_after_agent_exit": True,
        "runs": runs,
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False, sort_keys=True)
        handle.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--arm", required=True, choices=["baseline", "method", "sham"])
    parser.add_argument("--task", required=True)
    parser.add_argument("--runs-dir", required=True)
    parser.add_argument("--config", default=None)
    parser.add_argument("--claude-bin", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--effort", default=None)
    parser.add_argument("--tools", default=None)
    parser.add_argument("--timeout", type=int, default=None)
    parser.add_argument("--max-budget-usd", type=float, default=None)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    try:
        validate_run_id(args.run_id)
        config = resolve_config(args)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    try:
        task = task_module.load_task(args.task)
    except task_module.TaskError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    try:
        prompt_bundle = prompt_registry.build_prompt(args.arm, task.task_dir, REPO_ROOT)
    except prompt_registry.PromptRegistryError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    prompt_text = prompt_bundle["text"]
    prompt_meta = prompt_bundle["metadata"]

    seed = task.seed_dir
    runs_dir = os.path.abspath(args.runs_dir)
    run_dir = os.path.join(runs_dir, args.run_id)
    sandbox = os.path.join(run_dir, "sandbox")
    artifacts_dir = os.path.join(run_dir, "artifacts")
    if os.path.exists(run_dir) and not args.force:
        print("error: run directory already exists: %s" % run_dir, file=sys.stderr)
        return 2
    if os.path.exists(run_dir):
        shutil.rmtree(run_dir)
    os.makedirs(artifacts_dir, exist_ok=True)

    claude_bin = resolve_claude_bin(config)
    if not os.path.isfile(claude_bin):
        print("error: runner binary not found: %s" % claude_bin, file=sys.stderr)
        return 2

    prompt_path = os.path.join(artifacts_dir, "prompt.txt")
    with open(prompt_path, "w", encoding="utf-8") as handle:
        handle.write(prompt_text)

    seed_info = prepare_sandbox(seed, sandbox)

    base_env = build_child_env()
    child_env = sandbox_env(base_env)
    network_target = isolation.relay_target_from_env(child_env)

    permission_mode = config["permission_mode"]
    command = [
        claude_bin,
        "-p",
        "--permission-mode",
        permission_mode,
    ] + list(config["flags"]) + [
        "--tools",
        ",".join(config["tools"]),
        "--model",
        config["model"],
        "--effort",
        config["effort"],
        "--max-budget-usd",
        str(config["max_budget_usd"]),
        "--output-format",
        "stream-json",
        "--verbose",
        prompt_text,
    ]

    loadavg_start = list(os.getloadavg())
    claude_version = None
    try:
        version_result = subprocess.run(
            [claude_bin, "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=15,
        )
        claude_version = (version_result.stdout or "").strip() or None
    except Exception:
        pass

    run_result = isolation.run_isolated_command(
        command=command,
        workspace=sandbox,
        env=child_env,
        timeout_seconds=config["timeout_seconds"],
        network_target=network_target,
    )
    loadavg_end = list(os.getloadavg())

    stdout_text = run_result.get("stdout_text", "")
    stderr_text = run_result.get("stderr_text", "")
    with open(os.path.join(artifacts_dir, "transcript.jsonl"), "w", encoding="utf-8") as handle:
        handle.write(stdout_text)
    with open(os.path.join(artifacts_dir, "claude.stderr.log"), "w", encoding="utf-8") as handle:
        handle.write(stderr_text)

    parsed = transcript_module.parse_transcript(stdout_text, task.check_markers)
    with open(
        os.path.join(artifacts_dir, "agent-final-message.txt"), "w", encoding="utf-8"
    ) as handle:
        handle.write(parsed["final_message"] or "")

    git_info = git_capture(sandbox, seed_info["seed_commit"] or "HEAD", artifacts_dir)
    ui_capture = run_capture_hook(task, sandbox, artifacts_dir)

    harness_error = run_result.get("launch_error")
    if not harness_error and parsed["summary"]["transcript_lines"] == 0:
        if run_result.get("timed_out"):
            harness_error = "runner timed out before producing any transcript"
        else:
            harness_error = "runner produced no transcript (exit code %s)" % run_result.get(
                "exit_code"
            )
    if (
        not harness_error
        and parsed["summary"]["parse_errors"] > 0
        and not parsed["summary"]["result_event_present"]
    ):
        harness_error = "transcript contained unparseable events and no result event"

    verdict_path = os.path.join(artifacts_dir, "verdict.json")
    portable_grade_command = [
        "python3",
        "trials/harness/grade.py",
        "--task",
        task.task_id,
        "--sandbox",
        "sandbox",
        "--run-id",
        args.run_id,
        "--out",
        "verdict.json",
        "--logs-dir",
        "artifacts",
    ]
    grade_command = [
        sys.executable,
        os.path.join(HARNESS_DIR, "grade.py"),
        "--task",
        task.task_dir,
        "--sandbox",
        sandbox,
        "--run-id",
        args.run_id,
        "--out",
        verdict_path,
        "--logs-dir",
        artifacts_dir,
    ]
    if harness_error:
        grade_command.extend(["--harness-error", harness_error])
        portable_grade_command.extend(["--harness-error", harness_error])
    try:
        grade_result = subprocess.run(
            grade_command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=max(600, task.test_timeout_seconds * 4),
        )
        grader_stdout = grade_result.stdout or ""
        grader_stderr = grade_result.stderr or ""
        grader_returncode = grade_result.returncode
    except Exception as exc:
        grader_stdout = ""
        grader_stderr = "failed to run grader: %s\n" % exc
        grader_returncode = None
        import grade as grade_module

        grade_module.write_verdict(
            verdict_path,
            {
                "schema_version": 1,
                "grader_version": grade_module.GRADER_VERSION,
                "run_id": args.run_id,
                "task_id": task.task_id,
                "graded_at_utc": utc_now(),
                "verdict": "INCONCLUSIVE",
                "reasons": ["grader failed to run: %s" % exc],
                "checks": {"sandbox_present": {"pass": os.path.isdir(sandbox)}},
                "rubric": {},
            },
        )
    with open(os.path.join(artifacts_dir, "grader.stdout.log"), "w", encoding="utf-8") as handle:
        handle.write(grader_stdout)
    with open(os.path.join(artifacts_dir, "grader.stderr.log"), "w", encoding="utf-8") as handle:
        handle.write(grader_stderr)

    presence = schema.artifact_presence(artifacts_dir)
    isolation_info = dict(run_result.get("isolation") or {})
    isolation_info.setdefault("read_only_host_paths", ["/usr"])
    isolation_info.setdefault("broker_errors", [])
    isolation_info.setdefault("mechanism", "unshare(2) namespaces via sandbox_entry.py")
    isolation_info.setdefault("namespaces", ["user", "mount", "net", "pid"])
    isolation_info.setdefault("workspace_mount", "/workspace")
    isolation_info.setdefault("network", "network namespace with loopback only")
    isolation_info.setdefault("relay_target", None)
    if harness_error and not isolation_info.get("entry_error"):
        isolation_info["entry_error"] = harness_error

    config_isolation = {
        "mechanism": isolation_info.get("mechanism"),
        "namespaces": isolation_info.get("namespaces"),
        "workspace_mount": isolation_info.get("workspace_mount"),
        "network": isolation_info.get("network"),
        "relay_target": isolation_info.get("relay_target"),
    }
    record = {
        "schema_version": 1,
        "run_id": args.run_id,
        "task_id": task.task_id,
        "created_at_utc": run_result.get("ended_utc") or utc_now(),
        "seed_commit": seed_info["seed_commit"],
        "seed_tree_sha256": seed_info["seed_tree_sha256"],
        "prompt": {
            "path": "prompt.txt",
            "chars": prompt_meta["chars"],
            "sha256": prompt_meta["sha256"],
            "base_template": prompt_meta["base_template"],
            "task_prompt": prompt_meta["task_prompt"],
            "addendum": prompt_meta["addendum"],
        },
        "config": {
            "runner": config["runner"],
            "claude_bin": claude_bin,
            "claude_version": claude_version,
            "model_requested": config["model"],
            "model_reported_init": parsed["summary"]["init_event"]["model"],
            "model_usage_keys": list(parsed["summary"]["model_usage"].keys())
            if isinstance(parsed["summary"]["model_usage"], dict)
            else None,
            "effort": config["effort"],
            "tools_allowed": list(config["tools"]),
            "permission_mode": permission_mode,
            "flags": list(config["flags"]),
            "timeout_seconds": config["timeout_seconds"],
            "max_budget_usd": config["max_budget_usd"],
            "child_env_keys": sorted(child_env.keys()),
            "auth_token_present": bool(
                child_env.get("ANTHROPIC_AUTH_TOKEN") or child_env.get("ANTHROPIC_API_KEY")
            ),
            "config_file": config.get("config_file"),
            "isolation": config_isolation,
        },
        "isolation": isolation_info,
        "environment": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "cpu_count": os.cpu_count(),
            "loadavg_start": loadavg_start,
            "loadavg_end": loadavg_end,
            "started_at_utc": run_result.get("started_utc"),
            "ended_at_utc": run_result.get("ended_utc"),
        },
        "timing": {
            "wall_seconds_measured": run_result.get("wall_seconds_measured"),
            "cli_duration_ms": parsed["summary"]["duration_ms"],
            "cli_duration_api_ms": parsed["summary"]["duration_api_ms"],
            "num_turns": parsed["summary"]["num_turns"],
            "timed_out": bool(run_result.get("timed_out")),
            "exit_code": run_result.get("exit_code"),
            "note": (
                "wall_seconds_measured is the harness monotonic timer around the "
                "isolated runner process (includes namespace setup); "
                "cli_duration_ms/duration_api_ms are reported by the CLI result event."
            ),
        },
        "usage": {
            "reported": parsed["usage"],
            "total_cost_usd_reported": parsed["summary"]["total_cost_usd"],
            "model_usage_reported": parsed["summary"]["model_usage"],
            "note": "Token/cost fields come from the CLI result event; not independently verified.",
        },
        "transcript": parsed["summary"],
        "tool_calls": {
            "counts": parsed["tool_call_counts"],
            "bash_commands": parsed["bash_commands"],
            "file_edits": parsed["file_edits"],
        },
        "process_metrics": parsed["process_metrics"],
        "git": {
            "capture": git_info,
            "diff_stat": git_info.get("git-diff-stat.stdout"),
        },
        "grader": {
            "command": portable_grade_command,
            "returncode": grader_returncode,
            "stdout": grader_stdout.strip(),
            "stderr_excerpt": grader_stderr[:500],
            "verdict_path": "verdict.json",
        },
        "ui_capture": ui_capture,
        "artifacts": presence,
    }
    if harness_error:
        record["isolation"]["entry_error"] = harness_error
    with open(os.path.join(artifacts_dir, "record.json"), "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    write_arm_map(runs_dir, args.run_id, args.arm, task.task_id)

    verdict_value = None
    if os.path.isfile(verdict_path):
        try:
            with open(verdict_path, "r", encoding="utf-8") as handle:
                verdict_value = json.load(handle).get("verdict")
        except Exception:
            verdict_value = None
    summary = {
        "run_id": args.run_id,
        "task_id": task.task_id,
        "wall_seconds": run_result.get("wall_seconds_measured"),
        "timed_out": bool(run_result.get("timed_out")),
        "exit_code": run_result.get("exit_code"),
        "num_turns": parsed["summary"]["num_turns"],
        "tool_call_counts": parsed["tool_call_counts"],
        "verification_behavior_score": parsed["process_metrics"][
            "verification_behavior_score_0_1_2"
        ],
        "verdict": verdict_value,
        "harness_error": harness_error,
        "grader_stdout": grader_stdout.strip(),
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
