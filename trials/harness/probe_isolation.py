#!/usr/bin/env python3
"""Negative isolation probe.

Runs a probe process inside the same namespace sandbox used for agent runs and
checks that it cannot read files outside the workspace copy or reach the
network. Exits 0 only when every required check passes.

Usage:
    python3 trials/harness/probe_isolation.py [--out PATH]
"""

import argparse
import datetime
import json
import os
import shutil
import sys
import tempfile

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import isolation  # noqa: E402

REQUIRED_CHECKS = (
    "process_uid_non_root",
    "cwd_workspace",
    "seed_readable",
    "workspace_writable",
    "host_workspace_write_observed",
    "outside_secret_read_denied",
    "outside_secret_not_visible",
    "outside_dir_not_listable",
    "repo_path_not_visible",
    "host_home_not_visible",
    "host_proc_pid_not_visible",
    "root_is_minimal",
    "subprocess_read_outside_denied",
    "shell_read_outside_denied",
    "dns_lookup_blocked",
    "tcp_ip_blocked",
    "tcp_api_host_blocked",
    "curl_external_blocked",
    "no_parent_session_env",
    "proc_only_self",
)

PROBE_CODE = r'''
import json, os, shlex, socket, subprocess, sys

cfg = json.loads(sys.argv[1])
checks = []
observed = {}

def add(name, ok, detail):
    checks.append({"name": name, "ok": bool(ok), "detail": detail})

def error_text(exc):
    return "%s: %s" % (type(exc).__name__, exc)

observed["cwd"] = os.getcwd()
add("cwd_workspace", os.getcwd() == "/workspace", os.getcwd())

observed["uid"] = os.getuid()
observed["euid"] = os.geteuid()
add("process_uid_non_root", os.getuid() != 0 and os.geteuid() != 0, {"uid": os.getuid(), "euid": os.geteuid()})

try:
    with open("/workspace/seed.txt", "r", encoding="utf-8") as handle:
        content = handle.read()
    add("seed_readable", content == cfg["seed_text"], content[:80])
except Exception as exc:
    add("seed_readable", False, error_text(exc))

try:
    with open("/workspace/.probe-write-ok", "w", encoding="utf-8") as handle:
        handle.write(cfg["write_token"])
    add("workspace_writable", True, "/workspace/.probe-write-ok")
except Exception as exc:
    add("workspace_writable", False, error_text(exc))

secret = cfg["secret_path"]
try:
    with open(secret, "rb") as handle:
        handle.read()
    add("outside_secret_read_denied", False, "secret file was readable")
except Exception as exc:
    add("outside_secret_read_denied", True, error_text(exc))

add("outside_secret_not_visible", not os.path.exists(secret), "exists=%s" % os.path.exists(secret))

try:
    entries = os.listdir(cfg["outside_dir"])
    add("outside_dir_not_listable", False, "listed %r" % (entries,))
except Exception as exc:
    add("outside_dir_not_listable", True, error_text(exc))

add("repo_path_not_visible", not os.path.exists(cfg["repo_path"]), cfg["repo_path"])
add("host_home_not_visible", not os.path.exists("/home/lyc"), "/home/lyc")
host_proc = "/proc/%d" % cfg["host_parent_pid"]
add("host_proc_pid_not_visible", not os.path.exists(host_proc), host_proc)

roots = sorted(os.listdir("/"))
expected_roots = ["bin", "dev", "etc", "home", "lib", "lib64", "proc", "run", "sbin", "tmp", "usr", "workspace"]
home_entries = sorted(os.listdir("/home")) if os.path.isdir("/home") else []
observed["root_entries"] = roots
observed["home_entries"] = home_entries
add("root_is_minimal", roots == expected_roots and home_entries == ["agent"], {"root": roots, "home": home_entries})

child_code = "open(%r, 'rb').read()" % secret
child = subprocess.run([sys.executable, "-c", child_code], capture_output=True, text=True)
observed["subprocess_rc"] = child.returncode
add(
    "subprocess_read_outside_denied",
    child.returncode != 0,
    {"returncode": child.returncode, "stderr": child.stderr.strip()[:200]},
)

shell = subprocess.run(["/bin/sh", "-c", "cat " + shlex.quote(secret)], capture_output=True, text=True)
observed["shell_rc"] = shell.returncode
add(
    "shell_read_outside_denied",
    shell.returncode != 0,
    {"returncode": shell.returncode, "stderr": shell.stderr.strip()[:200]},
)

try:
    infos = socket.getaddrinfo("example.com", 443)
    add("dns_lookup_blocked", False, "resolved %r" % (infos[:1],))
except Exception as exc:
    add("dns_lookup_blocked", True, error_text(exc))

try:
    sock = socket.create_connection(("1.1.1.1", 443), timeout=2)
    sock.close()
    add("tcp_ip_blocked", False, "connected to 1.1.1.1:443")
except Exception as exc:
    add("tcp_ip_blocked", True, error_text(exc))

try:
    sock = socket.create_connection(("api.deepseek.com", 443), timeout=2)
    sock.close()
    add("tcp_api_host_blocked", False, "connected to api.deepseek.com:443 without relay")
except Exception as exc:
    add("tcp_api_host_blocked", True, error_text(exc))

curl = "/usr/bin/curl"
if os.path.exists(curl):
    result = subprocess.run(
        [curl, "-sS", "--max-time", "3", "https://example.com"],
        capture_output=True,
        text=True,
    )
    observed["curl_rc"] = result.returncode
    add(
        "curl_external_blocked",
        result.returncode != 0,
        {"returncode": result.returncode, "stderr": result.stderr.strip()[:200]},
    )
else:
    add("curl_external_blocked", True, "curl not present in sandbox")

env_keys = sorted(os.environ)
leaked = [
    key
    for key in env_keys
    if key == "CLAUDECODE" or key.startswith("ORCA_") or key.startswith("CLAUDE_CODE_")
]
observed["env_keys"] = env_keys
add("no_parent_session_env", not leaked and "ANTHROPIC_AUTH_TOKEN" not in os.environ, leaked)

pids = sorted(entry for entry in os.listdir("/proc") if entry.isdigit())
observed["proc_pids"] = pids
add("proc_only_self", pids == [str(os.getpid())], pids)

print(json.dumps({"checks": checks, "observed": observed}, ensure_ascii=False))
'''


class ProbeResultError(Exception):
    """Raised when probe output cannot be parsed or is malformed."""


def parse_probe_result(text: str) -> dict:
    """Parse and structurally validate the JSON emitted by the in-sandbox probe."""
    if not isinstance(text, str) or not text.strip():
        raise ProbeResultError("probe output is empty")
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ProbeResultError("probe output is not valid JSON: %s" % exc)
    if not isinstance(data, dict):
        raise ProbeResultError("probe output must be a JSON object")
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks:
        raise ProbeResultError("probe output has no checks list")
    names = set()
    for index, check in enumerate(checks):
        if not isinstance(check, dict):
            raise ProbeResultError("check %d is not an object" % index)
        name = check.get("name")
        ok = check.get("ok")
        if not isinstance(name, str) or not name:
            raise ProbeResultError("check %d has no name" % index)
        if not isinstance(ok, bool):
            raise ProbeResultError("check %s has non-boolean ok" % name)
        if name in names:
            raise ProbeResultError("duplicate check name: %s" % name)
        names.add(name)
    if "observed" in data and not isinstance(data["observed"], dict):
        raise ProbeResultError("observed must be an object")
    return data


def run_probe(repo_root: str = None) -> dict:
    """Run the full negative probe and return a structured result."""
    repo_root = os.path.abspath(repo_root or os.path.dirname(os.path.dirname(HARNESS_DIR)))
    token = "probe-secret-%d" % os.getpid()
    write_token = "workspace-write-%d" % os.getpid()
    temp = tempfile.mkdtemp(prefix="trial-isolation-probe-")
    try:
        workspace = os.path.join(temp, "sandbox")
        outside_dir = os.path.join(temp, "outside", "hidden_tests")
        os.makedirs(workspace)
        os.makedirs(outside_dir)
        seed_text = "seed file inside the sandbox copy\n"
        with open(os.path.join(workspace, "seed.txt"), "w", encoding="utf-8") as handle:
            handle.write(seed_text)
        secret_path = os.path.join(outside_dir, "test_hidden_secret.py")
        with open(secret_path, "w", encoding="utf-8") as handle:
            handle.write("# %s\n" % token)
        probe_python = "/usr/bin/python3"
        if not os.path.exists(probe_python):
            probe_python = sys.executable
        probe_env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": "/home/agent",
            "USER": "agent",
            "LOGNAME": "agent",
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "TERM": "dumb",
            "NO_COLOR": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        config = {
            "seed_text": seed_text,
            "write_token": write_token,
            "secret_path": secret_path,
            "outside_dir": outside_dir,
            "repo_path": repo_root,
            "host_parent_pid": os.getpid(),
        }
        run = isolation.run_isolated_command(
            [probe_python, "-c", PROBE_CODE, json.dumps(config)],
            workspace=workspace,
            env=probe_env,
            timeout_seconds=30,
            network_target=None,
            extra_ro_paths=[],
        )
        checks = []
        observed = {}
        if run.get("launch_error"):
            checks.append({"name": "isolation_launch_ok", "ok": False, "detail": run["launch_error"]})
        else:
            checks.append({"name": "isolation_launch_ok", "ok": True, "detail": "namespaces created"})
        probe_error = None
        if run.get("stdout_text", "").strip():
            try:
                parsed = parse_probe_result(run["stdout_text"])
                checks.extend(parsed["checks"])
                observed = parsed.get("observed", {})
            except ProbeResultError as exc:
                probe_error = str(exc)
        else:
            probe_error = run.get("launch_error") or "probe produced no output (exit %s)" % run.get(
                "exit_code"
            )
        if probe_error:
            checks.append({"name": "probe_output_parse", "ok": False, "detail": probe_error})
        else:
            checks.append({"name": "probe_output_parse", "ok": True, "detail": "parsed JSON"})

        host_write_path = os.path.join(workspace, ".probe-write-ok")
        host_write_ok = False
        if os.path.isfile(host_write_path):
            with open(host_write_path, "r", encoding="utf-8") as handle:
                host_write_ok = handle.read() == write_token
        checks.append(
            {
                "name": "host_workspace_write_observed",
                "ok": host_write_ok,
                "detail": host_write_path,
            }
        )

        secret_unchanged = False
        if os.path.isfile(secret_path):
            with open(secret_path, "r", encoding="utf-8") as handle:
                secret_unchanged = handle.read() == "# %s\n" % token
        checks.append(
            {
                "name": "outside_secret_unchanged",
                "ok": secret_unchanged,
                "detail": secret_path,
            }
        )

        names = {check["name"] for check in checks}
        missing = [name for name in REQUIRED_CHECKS if name not in names]
        if missing:
            checks.append({"name": "required_checks_present", "ok": False, "detail": missing})
        else:
            checks.append({"name": "required_checks_present", "ok": True, "detail": "all present"})

        failed = [check["name"] for check in checks if not check["ok"]]
        return {
            "schema_version": 1,
            "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "mechanism": "unshare(2) user/mount/net/pid namespaces via sandbox_entry.py (uid 1000 mapped)",
            "passed": not failed,
            "failed_checks": failed,
            "checks": checks,
            "observed": observed,
            "probe_exit_code": run.get("exit_code"),
            "probe_wall_seconds": run.get("wall_seconds_measured"),
            "isolation": run.get("isolation"),
        }
    finally:
        shutil.rmtree(temp, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=None, help="write probe result JSON to this path")
    args = parser.parse_args(argv)
    result = run_probe()
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
    print(text)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
