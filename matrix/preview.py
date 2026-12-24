import mimetypes
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PORT = 8781
DEFAULT_HOST = "127.0.0.1"
CORE_MOUNT = "/markbrief-core/"
CORE_ENTRY = "markbrief-core.js"

_TEXT_MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".yaml": "text/plain; charset=utf-8",
    ".yml": "text/plain; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".ttf": "font/ttf",
}


class PreviewError(Exception):
    pass


def resolve_core_dist(root, explicit=None):
    root_path = Path(root).resolve()
    if explicit:
        candidate = Path(explicit).expanduser()
    else:
        env_path = os.environ.get("MARKBRIEF_CORE_DIST")
        if env_path:
            candidate = Path(env_path).expanduser()
        else:
            candidate = root_path.parent.parent / "MarkBriefCore" / "dist"
    return candidate.resolve()


def _safe_file(base, relative):
    if not relative or relative.startswith("/") or "\\" in relative or "\x00" in relative:
        return None
    parts = [part for part in relative.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        return None
    base_resolved = Path(base).resolve()
    candidate = (base_resolved / Path(*parts)).resolve()
    if candidate != base_resolved and base_resolved not in candidate.parents:
        return None
    return candidate if candidate.is_file() else None


def resolve_preview_path(url_path, root, core_dist):
    parsed = urllib.parse.urlsplit(url_path)
    path = urllib.parse.unquote(parsed.path)
    if not path or "\x00" in path:
        return None
    if path in ("/viewer", "/viewer/"):
        return _safe_file(root, "viewer/index.html")
    if path == "/":
        return _safe_file(root, "viewer/index.html")
    if path.startswith(CORE_MOUNT):
        return _safe_file(core_dist, path[len(CORE_MOUNT):])
    return _safe_file(root, path[1:])


def content_type_for(path):
    path = Path(path)
    if path.suffix.lower() in _TEXT_MIME:
        return _TEXT_MIME[path.suffix.lower()]
    guess, _ = mimetypes.guess_type(str(path))
    return guess or "application/octet-stream"


class PreviewHandler(BaseHTTPRequestHandler):
    server_version = "MatrixPreview/1.0"

    def do_GET(self):
        self._respond(send_body=True)

    def do_HEAD(self):
        self._respond(send_body=False)

    def log_message(self, format, *args):
        return

    def _redirect(self, location):
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _send(self, status, body, content_type, send_body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if send_body:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _respond(self, send_body):
        path = urllib.parse.urlsplit(self.path).path
        if path in ("", "/", "/viewer"):
            self._redirect("/viewer/")
            return
        target = resolve_preview_path(self.path, self.server.repo_root, self.server.core_dist)
        if target is None:
            self._send(404, b"Not found\n", "text/plain; charset=utf-8", send_body)
            return
        try:
            body = target.read_bytes()
        except OSError:
            self._send(404, b"Not found\n", "text/plain; charset=utf-8", send_body)
            return
        self._send(200, body, content_type_for(target), send_body)


class PreviewServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, repo_root, core_dist):
        self.repo_root = Path(repo_root).resolve()
        self.core_dist = Path(core_dist).resolve()
        super().__init__(address, PreviewHandler)


def create_preview_server(port=DEFAULT_PORT, host=DEFAULT_HOST, root=None, core_dist=None):
    root_path = Path(root).resolve() if root is not None else REPO_ROOT
    core_path = resolve_core_dist(root_path, core_dist)
    entry = core_path / CORE_ENTRY
    if not entry.is_file():
        raise PreviewError(
            "找不到 MarkBriefCore 构建产物: {}；请用 --core-dist PATH 或 MARKBRIEF_CORE_DIST 指定 MarkBriefCore/dist".format(entry)
        )
    try:
        return PreviewServer((host, port), root_path, core_path)
    except OSError as error:
        raise PreviewError("无法监听 {}:{}: {}".format(host, port, error)) from error


def serve_preview(port=DEFAULT_PORT, host=DEFAULT_HOST, root=None, core_dist=None):
    server = create_preview_server(port=port, host=host, root=root, core_dist=core_dist)
    url = "http://{}:{}/viewer/".format(host, server.server_port)
    print("MarkBrief 预览: {}".format(url), flush=True)
    print("按 Ctrl+C 停止", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(serve_preview())
