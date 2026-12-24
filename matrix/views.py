"""Local stdlib server and export command for the timeline and graph views.

The server rebuilds the view dataset from the data directory on every
``/api/matrix.json`` request, so editing ``data/`` appears on reload. Static
pages and assets live in the repository's ``views/`` directory.
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from .loader import DatasetError, load_dataset
from .view_data import build_view_data, dump_view_data

DEFAULT_VIEWS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "views"
)

PAGE_ROUTES = {
    "/": "index.html",
    "/timeline": "timeline.html",
    "/timeline.html": "timeline.html",
    "/graph": "graph.html",
    "/graph.html": "graph.html",
}

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".json": "application/json; charset=utf-8",
}


def _json_bytes(payload) -> bytes:
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


class ViewsServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, data_dir, views_dir=None):
        self.data_dir = os.path.abspath(data_dir)
        self.views_dir = os.path.abspath(views_dir or DEFAULT_VIEWS_DIR)
        self.assets_dir = os.path.join(self.views_dir, "assets")
        super().__init__(server_address, ViewsHandler)


class ViewsHandler(BaseHTTPRequestHandler):
    server_version = "MatrixViews/1.0"

    def log_message(self, format, *args):
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    def do_GET(self):
        self._handle(head=False)

    def do_HEAD(self):
        self._handle(head=True)

    def _method_not_allowed(self):
        self._respond(
            405,
            b"Method Not Allowed\n",
            "text/plain; charset=utf-8",
            head=False,
            extra_headers={"Allow": "GET, HEAD"},
        )

    do_POST = _method_not_allowed
    do_PUT = _method_not_allowed
    do_DELETE = _method_not_allowed
    do_PATCH = _method_not_allowed

    def _handle(self, head):
        path = urlsplit(self.path).path
        if path == "/api/matrix.json":
            self._serve_matrix_json(head)
            return
        if path in PAGE_ROUTES:
            self._serve_file(
                os.path.join(self.server.views_dir, PAGE_ROUTES[path]), head
            )
            return
        if path.startswith("/assets/"):
            self._serve_asset(path[len("/assets/"):], head)
            return
        self._respond(404, b"Not Found\n", "text/plain; charset=utf-8", head)

    def _serve_matrix_json(self, head):
        try:
            dataset = load_dataset(self.server.data_dir)
            payload = dump_view_data(build_view_data(dataset)).encode("utf-8")
        except DatasetError as error:
            payload = _json_bytes(
                {
                    "error": "数据校验失败",
                    "details": [str(entry) for entry in error.errors],
                }
            )
            self._respond(
                400,
                payload,
                "application/json; charset=utf-8",
                head,
                extra_headers={"Cache-Control": "no-store"},
            )
            return
        self._respond(
            200,
            payload,
            "application/json; charset=utf-8",
            head,
            extra_headers={"Cache-Control": "no-store"},
        )

    def _resolve_asset(self, encoded_relative):
        relative = unquote(encoded_relative)
        if not relative or "\x00" in relative:
            return None
        relative = relative.replace("\\", "/")
        if relative.startswith("/"):
            return None
        parts = relative.split("/")
        if any(part in ("", ".", "..") for part in parts):
            return None
        root = os.path.realpath(self.server.assets_dir)
        candidate = os.path.realpath(os.path.join(root, *parts))
        try:
            if os.path.commonpath([root, candidate]) != root:
                return None
        except ValueError:
            return None
        extension = os.path.splitext(candidate)[1].lower()
        if extension not in CONTENT_TYPES:
            return None
        if not os.path.isfile(candidate):
            return None
        return candidate, CONTENT_TYPES[extension]

    def _serve_asset(self, encoded_relative, head):
        resolved = self._resolve_asset(encoded_relative)
        if resolved is None:
            self._respond(404, b"Not Found\n", "text/plain; charset=utf-8", head)
            return
        path, content_type = resolved
        self._respond_file(path, content_type, head)

    def _serve_file(self, path, head):
        extension = os.path.splitext(path)[1].lower()
        content_type = CONTENT_TYPES.get(extension, "application/octet-stream")
        self._respond_file(path, content_type, head)

    def _respond_file(self, path, content_type, head):
        try:
            with open(path, "rb") as handle:
                body = handle.read()
        except OSError:
            self._respond(404, b"Not Found\n", "text/plain; charset=utf-8", head)
            return
        self._respond(
            200,
            body,
            content_type,
            head,
            extra_headers={"Cache-Control": "no-cache"},
        )

    def _respond(self, status, body, content_type, head, extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if not head:
            self.wfile.write(body)


def create_server(data_dir, host="127.0.0.1", port=8782, views_dir=None):
    """Create a configured ``ViewsServer`` (useful for tests and ``serve``)."""
    return ViewsServer((host, port), data_dir, views_dir=views_dir)


def export_views(data_dir, out_path=None):
    """CLI action: write the view dataset JSON to ``out_path`` or stdout."""
    try:
        payload = dump_view_data(build_view_data(load_dataset(data_dir)))
    except DatasetError as error:
        for entry in error.errors:
            print(entry, file=sys.stderr)
        return 1
    text = payload + "\n"
    if out_path:
        try:
            with open(out_path, "w", encoding="utf-8") as handle:
                handle.write(text)
        except OSError as error:
            print(f"错误: 无法写入 {out_path}: {error}", file=sys.stderr)
            return 1
        print(f"已导出 {out_path}")
        return 0
    try:
        sys.stdout.write(text)
        sys.stdout.flush()
    except BrokenPipeError:
        return 0
    return 0


def serve_views(data_dir, host="127.0.0.1", port=8782, views_dir=None):
    """CLI action: serve the views and live JSON endpoint until interrupted."""
    try:
        build_view_data(load_dataset(data_dir))
    except DatasetError as error:
        print(
            f"警告: 数据校验失败，/api/matrix.json 将返回错误（{len(error.errors)} 条）",
            file=sys.stderr,
        )
    server = create_server(data_dir, host=host, port=port, views_dir=views_dir)
    actual_port = server.server_address[1]
    display_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    base = f"http://{display_host}:{actual_port}"
    print(f"视图服务已启动: {base}/", flush=True)
    print(f"  时间轴: {base}/timeline", flush=True)
    print(f"  知识图谱: {base}/graph", flush=True)
    print(f"  数据接口: {base}/api/matrix.json", flush=True)
    print(f"数据目录: {server.data_dir}（每次请求实时读取，修改后刷新页面即可）", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()
    return 0
