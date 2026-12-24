import http.client
import json
import shutil
import threading
from pathlib import Path

import pytest

from matrix.cli import main
from matrix.loader import load_dataset
from matrix.view_data import export_view_data
from matrix.views import create_server

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def running_server():
    servers = []

    def start(data_dir):
        server = create_server(str(data_dir), host="127.0.0.1", port=0)
        server.quiet = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        servers.append((server, thread))
        return server.server_address[1]

    yield start
    for server, thread in servers:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def request(port, path, method="GET", headers=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request(method, path, headers=headers or {})
        response = connection.getresponse()
        body = response.read()
        return response.status, dict(response.getheaders()), body
    finally:
        connection.close()


def test_routes_and_json_endpoint(running_server):
    port = running_server(DATA_DIR)
    expected = export_view_data(str(DATA_DIR))

    status, headers, body = request(port, "/")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    assert b"/timeline" in body and b"/graph" in body

    for route in ("/timeline", "/graph", "/timeline.html", "/graph.html"):
        status, headers, body = request(port, route)
        assert status == 200, route
        assert headers["Content-Type"].startswith("text/html")
        assert b"<html" in body.lower()

    for asset in ("/assets/theme.css", "/assets/common.js"):
        status, headers, _ = request(port, asset)
        assert status == 200, asset
        assert headers["X-Content-Type-Options"] == "nosniff"

    status, headers, body = request(port, "/api/matrix.json")
    assert status == 200
    assert headers["Content-Type"].startswith("application/json")
    assert headers["Cache-Control"] == "no-store"
    payload = json.loads(body.decode("utf-8"))
    assert payload["meta"]["counts"] == expected["meta"]["counts"]
    assert [m["id"] for m in payload["methods"]] == [m["id"] for m in expected["methods"]]
    assert len(payload["claims"]) == expected["meta"]["counts"]["claims"]
    assert payload["entities"] == expected["entities"]
    assert payload["meta"]["counts"]["entities"] == len(payload["entities"])

    status, _, _ = request(port, "/api/matrix.json", method="HEAD")
    assert status == 200
    status, headers, body = request(port, "/api/matrix.json", method="HEAD")
    assert body == b""
    assert int(headers["Content-Length"]) > 0

    status, headers, _ = request(port, "/api/matrix.json", method="POST")
    assert status == 405
    assert headers["Allow"] == "GET, HEAD"

    status, _, _ = request(port, "/no-such-page")
    assert status == 404


def test_invalid_data_returns_json_error_and_pages_still_render(running_server):
    port = running_server(FIXTURES / "invalid" / "bad-url")

    status, headers, body = request(port, "/api/matrix.json")
    assert status == 400
    assert headers["Content-Type"].startswith("application/json")
    assert headers["Cache-Control"] == "no-store"
    payload = json.loads(body.decode("utf-8"))
    assert payload["error"]
    assert any("bad-url" in detail for detail in payload["details"])

    for route in ("/", "/timeline", "/graph", "/assets/common.js"):
        status, _, _ = request(port, route)
        assert status == 200, route


def test_asset_path_traversal_is_blocked(running_server):
    port = running_server(DATA_DIR)
    attacks = [
        "/assets/../matrix/model.py",
        "/assets/%2e%2e/%2e%2e/README.md",
        "/assets/..%2f..%2fREADME.md",
        "/assets/%2e%2e%5cREADME.md",
        "/assets//etc/passwd",
        "/assets/%2fetc%2fpasswd",
        "/assets/..%252fREADME.md",
        "/assets/subdir/../../README.md",
        "/assets/",
        "/assets/nope.js",
        "/matrix/model.py",
        "/README.md",
        "/assets/%00.js",
    ]
    for path in attacks:
        status, _, body = request(port, path)
        assert status in (403, 404), (path, status)
        assert b"def load_dataset" not in body
        assert "# AI 实践矩阵".encode("utf-8") not in body

    status, _, body = request(port, "/assets/common.js")
    assert status == 200
    assert b"MatrixViews" in body


def test_endpoint_rebuilds_live_from_data_dir(running_server, tmp_path):
    data_dir = tmp_path / "data"
    shutil.copytree(DATA_DIR, data_dir)
    original = load_dataset(str(data_dir))
    port = running_server(data_dir)

    status, _, body = request(port, "/api/matrix.json")
    assert status == 200
    first = json.loads(body.decode("utf-8"))
    assert first["meta"]["counts"]["methods"] == len(original.methods)
    first_entity_count = first["meta"]["counts"]["entities"]

    with open(data_dir / "methods.yaml", "a", encoding="utf-8") as handle:
        handle.write(
            "\n- id: live-seventh-method\n"
            "  problem: 热加载问题。\n"
            "  method: 热加载方法：刷新后出现。\n"
        )
    (data_dir / "sources" / "zz-live.yaml").write_text(
        "- id: live-seventh-source\n"
        "  group: kol\n"
        "  org: Live Org\n"
        "  title: Live Source\n"
        "  url: https://example.com/live\n"
        "  format: article\n"
        "  evidence: first-party\n"
        "  published: 2027-01-05\n"
        "  accessed: 2026-12-24\n",
        encoding="utf-8",
    )
    (data_dir / "claims" / "zz-live.yaml").write_text(
        "- id: live-seventh-claim\n"
        "  source_id: live-seventh-source\n"
        "  method_id: live-seventh-method\n"
        "  quote: Live quote.\n"
        "  quote_kind: direct\n"
        "  locator: Section 1\n"
        "  meaning: Live meaning.\n"
        "  applies_when: 测试验证时。\n"
        "  limits: Live limits.\n",
        encoding="utf-8",
    )

    status, _, body = request(port, "/api/matrix.json")
    assert status == 200
    second = json.loads(body.decode("utf-8"))
    assert second["meta"]["counts"]["methods"] == len(original.methods) + 1
    live = next(m for m in second["methods"] if m["id"] == "live-seventh-method")
    assert live["label"] == "热加载方法"
    assert live["claim_count"] == 1
    assert live["source_count"] == 1
    assert second["meta"]["counts"]["entities"] == first_entity_count + 1
    live_entity = next(
        entity for entity in second["entities"]
        if "live-seventh-source" in entity["source_ids"]
    )
    assert live_entity["name"] == "Live Org"
    assert live_entity["claim_count"] == 1
    assert live_entity["method_ids"] == ["live-seventh-method"]


def test_views_export_cli_stdout_and_file(tmp_path, capsys):
    minimal = FIXTURES / "minimal"
    assert main(["views", "export", "--data", str(minimal)]) == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["meta"]["counts"]["methods"] == 1
    assert payload["meta"]["counts"]["sources"] == 1
    assert captured.err == ""

    out = tmp_path / "view.json"
    assert main(["views", "export", "--data", str(minimal), "--out", str(out)]) == 0
    captured = capsys.readouterr()
    assert str(out) in captured.out
    assert json.loads(out.read_text(encoding="utf-8"))["meta"]["counts"]["claims"] == 1


def test_views_export_cli_invalid_data(tmp_path, capsys):
    rc = main(["views", "export", "--data", str(FIXTURES / "invalid" / "bad-url")])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "bad-url" in captured.err
