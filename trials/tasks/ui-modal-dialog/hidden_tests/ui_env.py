"""Host-side Playwright/Chromium environment for the UI task hidden checks."""

import contextlib
import functools
import glob
import http.server
import json
import os
import shutil
import subprocess
import tempfile
import threading


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@contextlib.contextmanager
def serve_directory(root):
    handler = functools.partial(_QuietHandler, directory=root)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield "http://127.0.0.1:%d" % server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _node_major(path):
    try:
        completed = subprocess.run(
            [path, "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
        )
    except Exception:
        return None
    version = (completed.stdout or "").strip().lstrip("v")
    major = version.split(".")[0]
    return int(major) if major.isdigit() else None


def resolve_node():
    candidates = []
    if os.environ.get("TRIAL_NODE_BIN"):
        candidates.append(os.environ["TRIAL_NODE_BIN"])
    for pattern in (
        "/home/lyc/.nvm/versions/node/*/bin/node",
        os.path.expanduser("~/.nvm/versions/node/*/bin/node"),
    ):
        candidates.extend(sorted(glob.glob(pattern), reverse=True))
    which = shutil.which("node")
    if which:
        candidates.append(which)
    for candidate in candidates:
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            major = _node_major(candidate)
            if major is not None and major >= 18:
                return candidate
    raise RuntimeError(
        "Node.js >= 18 not found; set TRIAL_NODE_BIN or install Node 22"
    )


def resolve_playwright_module():
    candidates = [
        os.environ.get("TRIAL_PLAYWRIGHT_MODULE"),
        os.environ.get("PLAYWRIGHT_MODULE"),
        "/tmp/task-window-pw/node_modules/playwright/index.mjs",
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    raise RuntimeError(
        "Playwright module not found; set TRIAL_PLAYWRIGHT_MODULE to playwright/index.mjs"
    )


def resolve_chromium():
    explicit = os.environ.get("TRIAL_CHROMIUM_BIN")
    if explicit and os.path.isfile(explicit):
        return explicit
    matches = []
    for pattern in (
        "/home/lyc/.cache/ms-playwright/chromium-*/chrome-linux/chrome",
        os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux/chrome"),
    ):
        matches.extend(glob.glob(pattern))
    matches = sorted(set(matches), reverse=True)
    if matches:
        return matches[0]
    raise RuntimeError(
        "Chromium executable not found; set TRIAL_CHROMIUM_BIN"
    )


def resolve_chromium_libs():
    explicit = os.environ.get("TRIAL_CHROMIUM_LIBS")
    if explicit and os.path.isdir(explicit):
        return explicit
    default = "/tmp/chromium-libs/usr/lib/x86_64-linux-gnu"
    if os.path.isdir(default):
        return default
    return None


def driver_env():
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", tempfile.gettempdir()),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
    }
    libs = resolve_chromium_libs()
    if libs:
        existing = os.environ.get("LD_LIBRARY_PATH")
        env["LD_LIBRARY_PATH"] = libs + (":" + existing if existing else "")
    return env


def run_ui_checks(hidden_dir, root, screenshot=None, mode="checks", timeout=120):
    node = resolve_node()
    playwright = resolve_playwright_module()
    chrome = resolve_chromium()
    script = os.path.join(hidden_dir, "ui_checks.mjs")
    with serve_directory(root) as base_url:
        command = [
            node,
            script,
            "--url",
            base_url + "/index.html",
            "--playwright",
            playwright,
            "--chrome",
            chrome,
            "--mode",
            mode,
        ]
        if screenshot:
            command.extend(["--screenshot", screenshot])
        completed = subprocess.run(
            command,
            env=driver_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )
    result = None
    lines = [line for line in (completed.stdout or "").splitlines() if line.strip()]
    if lines:
        try:
            result = json.loads(lines[-1])
        except ValueError:
            result = None
    return {
        "returncode": completed.returncode,
        "stdout": completed.stdout or "",
        "stderr": completed.stderr or "",
        "result": result,
    }
