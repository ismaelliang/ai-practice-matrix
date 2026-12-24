"""Namespace-based isolation for one agent run.

Launches sandbox_entry.py, which calls unshare(2) to create user, mount,
network and PID namespaces (mapping a single non-root uid/gid inside; the
Claude Code CLI refuses bypassPermissions as root) and builds a minimal root
filesystem:

- writable mount: only a fresh copy of the task sandbox at /workspace
- read-only mounts: /usr, the runner binary's install directory, a minimal /etc
- fresh /proc for the new PID namespace, loopback-only network namespace
- no host /home, /tmp, repo, task directory or hidden tests visible

The model CLI still needs the provider API. To keep every other network
destination unreachable, the namespace has no route except loopback; an
allowlisted broker in the parent connects only to the API host parsed from
ANTHROPIC_BASE_URL and hands the connected socket into the namespace over a
Unix socket the sandbox cannot reach. The agent's `/etc/hosts` maps that one
hostname to the loopback relay. All other DNS names and IPs fail.
"""

import datetime
import json
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from typing import Dict, List, Optional, Tuple

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
ENTRY_SCRIPT = os.path.join(HARNESS_DIR, "sandbox_entry.py")
SETUP_ERROR_EXIT = 125
_BROAD_HOST_PATHS = {
    "/",
    "/home",
    "/home/lyc",
    "/tmp",
    "/usr",
    "/etc",
    "/var",
    "/opt",
    "/run",
    "/proc",
    "/dev",
}
_SYSTEM_PREFIXES = ("/usr", "/bin", "/lib", "/lib64", "/sbin", "/etc", "/dev", "/proc")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class IsolationUnavailable(Exception):
    """Raised when the host cannot provide the required namespace isolation."""


def isolation_available() -> Tuple[bool, str]:
    if not os.path.isdir("/proc/self/ns") or not os.path.exists("/proc/self/ns/user"):
        return False, "/proc/self/ns/user not available"
    if not os.path.isfile(ENTRY_SCRIPT):
        return False, "sandbox_entry.py missing"
    sysctl = "/proc/sys/kernel/unprivileged_userns_clone"
    if os.path.exists(sysctl):
        try:
            with open(sysctl, "r", encoding="utf-8") as handle:
                if handle.read().strip() == "0":
                    return False, "unprivileged user namespaces are disabled"
        except OSError:
            pass
    try:
        import ctypes

        libc = ctypes.CDLL("libc.so.6", use_errno=True)
        if not hasattr(libc, "unshare"):
            return False, "libc unshare(2) not available"
    except OSError as exc:
        return False, "libc unavailable: %s" % exc
    return True, "ok"


def ensure_available():
    ok, reason = isolation_available()
    if not ok:
        raise IsolationUnavailable(
            "isolation is required before any trial run: %s" % reason
        )


def relay_target_from_env(env: Dict[str, str]) -> Optional[Tuple[str, int]]:
    url = env.get("ANTHROPIC_BASE_URL")
    if not url:
        return None
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    return parsed.hostname, int(port)


def default_extra_ro_paths(command_path: str) -> List[str]:
    """Host read-only paths needed to exec the runner binary inside the sandbox."""
    real = os.path.realpath(command_path)
    candidates: List[str] = []
    marker = "/.nvm/versions/node/"
    if marker in real:
        prefix, rest = real.split(marker, 1)
        version_dir = rest.split("/", 1)[0]
        candidates.append(prefix + marker + version_dir)
    parent = os.path.dirname(real)
    if parent and parent not in _BROAD_HOST_PATHS and not any(
        parent == prefix or parent.startswith(prefix + "/") for prefix in _SYSTEM_PREFIXES
    ):
        candidates.append(parent)
    elif os.path.exists(real):
        candidates.append(real)
    selected: List[str] = []
    for path in candidates:
        path = os.path.abspath(path)
        if any(path == prefix or path.startswith(prefix + "/") for prefix in _SYSTEM_PREFIXES):
            continue
        if path in _BROAD_HOST_PATHS:
            continue
        if any(path == other or path.startswith(other + "/") for other in selected):
            continue
        if not os.path.exists(path):
            continue
        selected = [other for other in selected if not other.startswith(path + "/")]
        selected.append(path)
    return selected


class RelayBroker:
    """Host-side allowlisted TCP connector handing sockets over SCM_RIGHTS."""

    def __init__(self, target_host: str, target_port: int):
        self.allowed_target = (target_host, int(target_port))
        self.directory = tempfile.mkdtemp(prefix="trial-relay-")
        os.chmod(self.directory, 0o700)
        self.socket_path = os.path.join(self.directory, "relay.sock")
        self.errors: List[str] = []
        self._server = None
        self._thread = None
        self._stop = threading.Event()

    def start(self):
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(self.socket_path)
        os.chmod(self.socket_path, 0o600)
        server.listen(16)
        server.settimeout(0.2)
        self._server = server
        self._thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._thread.start()

    def _accept_loop(self):
        while not self._stop.is_set():
            try:
                connection, _ = self._server.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=self._handle, args=(connection,), daemon=True).start()

    def _handle(self, connection):
        buffer = b""
        try:
            while not self._stop.is_set():
                while b"\n" not in buffer:
                    chunk = connection.recv(4096)
                    if not chunk:
                        return
                    buffer += chunk
                line, buffer = buffer.split(b"\n", 1)
                request = line.decode("utf-8", errors="replace").strip()
                if request.startswith("CONNECT "):
                    request = request[len("CONNECT "):]
                try:
                    host, port_text = request.rsplit(":", 1)
                    port = int(port_text)
                except ValueError:
                    connection.sendall(b"ERR malformed\n")
                    continue
                if (host, port) != self.allowed_target:
                    self.errors.append("rejected relay target %s:%s" % (host, port))
                    connection.sendall(b"ERR target not allowed\n")
                    continue
                upstream = None
                try:
                    upstream = socket.create_connection(self.allowed_target, timeout=15)
                    descriptor = upstream.fileno()
                    connection.sendmsg(
                        [b"OK\n"],
                        [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack("i", descriptor))],
                    )
                except OSError as exc:
                    self.errors.append("upstream connect failed: %s" % exc)
                    try:
                        connection.sendall(b"ERR upstream failed\n")
                    except OSError:
                        pass
                finally:
                    if upstream is not None:
                        upstream.close()
        except OSError:
            pass
        finally:
            try:
                connection.close()
            except OSError:
                pass

    def stop(self):
        self._stop.set()
        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=2)
        shutil.rmtree(self.directory, ignore_errors=True)


def _entry_python() -> str:
    for candidate in ("/usr/bin/python3", sys.executable):
        if candidate and os.path.isfile(candidate) and candidate.startswith("/usr/"):
            return candidate
    return sys.executable


def run_isolated_command(
    command: List[str],
    workspace: str,
    env: Dict[str, str],
    timeout_seconds: int,
    network_target: Optional[Tuple[str, int]] = None,
    extra_ro_paths: Optional[List[str]] = None,
    cwd: str = "/workspace",
) -> Dict[str, object]:
    """Run `command` inside a confined user/mount/net/pid namespace.

    Returns timing, exit code, captured stdout/stderr and isolation metadata.
    `launch_error` is set when isolation setup itself failed (not an agent failure).
    """
    workspace = os.path.abspath(workspace)
    started_utc = utc_now()
    started = time.monotonic()
    ok, reason = isolation_available()
    if not ok:
        return {
            "started_utc": started_utc,
            "ended_utc": utc_now(),
            "wall_seconds_measured": round(time.monotonic() - started, 3),
            "timed_out": False,
            "exit_code": None,
            "stdout_text": "",
            "stderr_text": "",
            "launch_error": "isolation unavailable: %s" % reason,
            "isolation": {"mechanism": "unshare(2) namespaces via sandbox_entry.py", "available": False, "reason": reason},
        }
    if not os.path.isdir(workspace):
        return {
            "started_utc": started_utc,
            "ended_utc": utc_now(),
            "wall_seconds_measured": round(time.monotonic() - started, 3),
            "timed_out": False,
            "exit_code": None,
            "stdout_text": "",
            "stderr_text": "",
            "launch_error": "workspace does not exist: %s" % workspace,
            "isolation": {"mechanism": "unshare(2) namespaces via sandbox_entry.py", "available": True},
        }
    if not command or not os.path.isfile(command[0]):
        return {
            "started_utc": started_utc,
            "ended_utc": utc_now(),
            "wall_seconds_measured": round(time.monotonic() - started, 3),
            "timed_out": False,
            "exit_code": None,
            "stdout_text": "",
            "stderr_text": "",
            "launch_error": "runner command not found: %s" % (command[0] if command else None),
            "isolation": {"mechanism": "unshare(2) namespaces via sandbox_entry.py", "available": True},
        }

    extra_paths = list(extra_ro_paths or []) + default_extra_ro_paths(command[0])
    deduped: List[str] = []
    for path in extra_paths:
        path = os.path.abspath(path)
        if path not in deduped and os.path.exists(path):
            deduped.append(path)

    broker = None
    hosts: Dict[str, str] = {}
    relay = None
    if network_target is not None:
        host, port = network_target
        broker = RelayBroker(host, port)
        broker.start()
        hosts[host] = "127.0.0.1"
        relay = {"control_socket": broker.socket_path, "host": host, "port": int(port)}

    newroot = tempfile.mkdtemp(prefix="trial-root-")
    config = {
        "newroot": newroot,
        "workspace": workspace,
        "extra_ro_paths": deduped,
        "hosts": hosts,
        "relay": relay,
        "command": list(command),
        "env": {str(key): str(value) for key, value in env.items()},
        "cwd": cwd,
    }
    unshare_command = [_entry_python(), ENTRY_SCRIPT]
    entry_env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "LANG": "C.UTF-8",
    }
    timed_out = False
    exit_code = None
    stdout_bytes = b""
    stderr_bytes = b""
    launch_error = None
    process = None
    try:
        try:
            process = subprocess.Popen(
                unshare_command,
                cwd="/",
                env=entry_env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
        except OSError as exc:
            launch_error = "failed to launch sandbox entry: %s" % exc
        if process is not None:
            try:
                stdout_bytes, stderr_bytes = process.communicate(
                    input=json.dumps(config).encode("utf-8"), timeout=timeout_seconds
                )
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(os.getpgid(process.pid), signal.SIGKILL)
                except OSError:
                    try:
                        process.kill()
                    except OSError:
                        pass
                try:
                    stdout_bytes, stderr_bytes = process.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    stdout_bytes, stderr_bytes = b"", b""
            exit_code = process.returncode
            stderr_text = (stderr_bytes or b"").decode("utf-8", errors="replace")
            if exit_code == SETUP_ERROR_EXIT:
                match = re.search(r"^\[isolation\].*$", stderr_text, re.MULTILINE)
                launch_error = match.group(0) if match else "isolation setup error (exit 125)"
    finally:
        if broker is not None:
            broker.stop()
        shutil.rmtree(newroot, ignore_errors=True)

    isolation_info = {
        "mechanism": "unshare(2) namespaces via sandbox_entry.py (user/mount/net/pid, uid 1000 mapped)",
        "namespaces": ["user", "mount", "net", "pid"],
        "workspace_mount": "/workspace",
        "read_only_host_paths": ["/usr"] + deduped,
        "network": (
            "network namespace with loopback only; allowlisted TCP relay to %s:%d "
            "(model API host) via SCM_RIGHTS" % network_target
            if network_target is not None
            else "network namespace with loopback only; no relay"
        ),
        "relay_target": (
            {"host": network_target[0], "port": int(network_target[1])}
            if network_target is not None
            else None
        ),
        "broker_errors": list(broker.errors) if broker is not None else [],
    }
    return {
        "started_utc": started_utc,
        "ended_utc": utc_now(),
        "wall_seconds_measured": round(time.monotonic() - started, 3),
        "timed_out": timed_out,
        "exit_code": exit_code,
        "stdout_text": (stdout_bytes or b"").decode("utf-8", errors="replace"),
        "stderr_text": (stderr_bytes or b"").decode("utf-8", errors="replace"),
        "launch_error": launch_error,
        "isolation": isolation_info,
    }
