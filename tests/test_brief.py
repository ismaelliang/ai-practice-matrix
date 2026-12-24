import http.client
import re
import threading
from pathlib import Path

import yaml

from matrix.cards import EntryKind, load_cards
from matrix.cli import _build_parser, main
from matrix.derive import derive_method_stats
from matrix.loader import load_dataset
from matrix.preview import (
    PreviewError,
    create_preview_server,
    resolve_core_dist,
    resolve_preview_path,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
BRIEF_PATH = REPO_ROOT / "MATRIX_BRIEF.md"
EXPECTED_COLORS = [
    "#0891b2",
    "#e11d48",
    "#d97706",
    "#059669",
    "#7c3aed",
    "#db2777",
    "#2563eb",
    "#0d9488",
    "#65a30d",
    "#ea580c",
]
NEW_METHOD_IDS = [
    "small-verifiable-increments",
    "encode-lessons-in-guardrails",
    "context-economy",
    "cross-model-review",
    "sample-multiple-and-select",
]
METHOD_CARD_IDS = ["verify-inside-loop", "align-goal-before-building"]


def diagram_spec_slugs():
    return sorted(
        path.stem.replace("_", "-")
        for path in (REPO_ROOT / "diagram_specs").glob("*.py")
        if path.name != "__init__.py"
    )


def read_brief():
    raw = BRIEF_PATH.read_bytes()
    text = raw.decode("utf-8")
    lines = text.splitlines()
    assert lines[0] == "---"
    end = lines.index("---", 1)
    frontmatter = yaml.safe_load("\n".join(lines[1:end]))
    body = "\n".join(lines[end + 1 :])
    return raw, text, frontmatter, body


def split_row(row):
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def h2_section(body, heading):
    start = body.index(heading)
    rest = body[start + len(heading) :]
    match = re.search(r"^## ", rest, flags=re.MULTILINE)
    return rest if match is None else rest[: match.start()]


def h3_section(section, heading):
    start = section.index(heading)
    rest = section[start + len(heading) :]
    match = re.search(r"^### ", rest, flags=re.MULTILINE)
    return rest if match is None else rest[: match.start()]


def method_section(body, method_id):
    match = re.search(r"^## \d+\. " + re.escape(method_id) + r" · .+$", body, flags=re.MULTILINE)
    assert match is not None, method_id
    return h2_section(body, match.group(0))


def parse_evidence(cell):
    return {name: int(count) for name, count in re.findall(r"([a-z-]+) (\d+)", cell)}


def test_brief_is_utf8_with_front_matter():
    raw, text, frontmatter, body = read_brief()

    assert raw.decode("utf-8") == text
    assert text.startswith("---\n")
    assert frontmatter["title"] == "AI 实践矩阵 · MarkBrief 简报"
    markmap = frontmatter["markmap"]
    assert markmap["initialExpandLevel"] == 2
    assert markmap["maxWidth"] >= 480
    assert markmap["spacingHorizontal"] > 0
    assert markmap["color"] == EXPECTED_COLORS
    assert all(re.fullmatch(r"#[0-9a-f]{6}", color) for color in markmap["color"])
    assert body.lstrip().startswith("# AI 实践矩阵")


def test_brief_declares_expandable_markdown_prefixes():
    _, _, frontmatter, _ = read_brief()

    expand = frontmatter["markbrief"]["expand"]
    assert expand == ["docs/method-cards/"]
    for prefix in expand:
        assert prefix.endswith("/")
        assert (REPO_ROOT / prefix).is_dir()


def test_how_to_read_explains_expandable_method_cards():
    _, _, _, body = read_brief()
    how_to_read = h2_section(body, "## 怎么读")
    bullets = [line.strip() for line in how_to_read.splitlines() if line.strip().startswith("- ")]

    assert len(bullets) == 7
    for phrase in ("每个方法一行", "四类来源", "证据分级", "点图看大图", "配图范围", "计数口径"):
        assert phrase in how_to_read
    bullet = next(line for line in bullets if "完整方法卡" in line)
    assert "圆圈" in bullet
    assert "原地" in bullet
    assert "Markdown 方法卡" in bullet
    assert "链接文字" in bullet
    assert "新的标签页" in bullet
    assert "原始文件" in bullet


def test_image_links_exist_and_have_diagram_kit_specs():
    _, _, _, body = read_brief()
    dataset = load_dataset(str(DATA_DIR))
    slugs = diagram_spec_slugs()
    assert "matrix-overview" in slugs
    assert len(slugs) == 7
    expected = {"diagrams/{}.png".format(slug) for slug in slugs}

    images = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", body)

    assert len(images) == len(slugs)
    assert set(images) == expected
    assert list((REPO_ROOT / "diagrams").glob("*.excalidraw")) == []
    for relative in images:
        image_path = REPO_ROOT / relative
        assert image_path.is_file(), relative
        assert image_path.stat().st_size > 0
        assert image_path.suffix == ".png"
        slug = image_path.stem
        spec_path = REPO_ROOT / "diagram_specs" / (slug.replace("-", "_") + ".py")
        assert spec_path.is_file(), spec_path
        assert spec_path.stat().st_size > 0
        assert '"slug": "{}"'.format(slug) in spec_path.read_text(encoding="utf-8")
        assert not image_path.with_suffix(".excalidraw").exists()
    for method in dataset.methods:
        section = method_section(body, method.id)
        diagram = h3_section(section, "### 方法图")
        if method.id in slugs:
            assert "![{} 方法图](diagrams/{}.png)".format(method.id, method.id) in diagram
        else:
            assert "待补" in diagram
            assert "![" not in diagram


def test_every_url_in_brief_is_a_data_source_url():
    _, _, _, body = read_brief()
    dataset = load_dataset(str(DATA_DIR))
    source_urls = {source.url for source in dataset.sources}

    urls = re.findall(r"https?://[^\s)\]]+", body)

    assert urls
    assert set(urls) <= source_urls

    links = re.findall(r"(?<!!)\[[^\]]*\]\(([^)]+)\)", body)
    for target in links:
        if target.startswith(("http://", "https://")):
            assert target in source_urls
        else:
            assert (REPO_ROOT / target).is_file(), target


def test_overview_table_matches_derive_for_all_methods():
    _, _, _, body = read_brief()
    dataset = load_dataset(str(DATA_DIR))
    stats = derive_method_stats(dataset)
    overview = h2_section(body, "## 总览对比")
    rows = [line for line in overview.splitlines() if re.match(r"^\| \d+ \|", line)]

    assert len(rows) == len(stats) == 11
    for rank, (row, expected) in enumerate(zip(rows, stats), 1):
        cells = split_row(row)
        assert len(cells) == 5
        rank_cell, method_cell, source_cell, claim_cell, evidence_cell = cells
        method_id, chinese_name = [part.strip() for part in method_cell.split("·", 1)]
        assert int(rank_cell) == rank
        assert method_id == expected.method.id
        assert chinese_name
        assert int(source_cell) == expected.source_count
        assert int(claim_cell) == expected.claim_count
        assert parse_evidence(evidence_cell) == {
            tier: count for tier, count in expected.evidence_counts.items() if count
        }


def test_all_methods_have_sections_with_matching_coverage_and_evidence():
    _, _, _, body = read_brief()
    dataset = load_dataset(str(DATA_DIR))
    stats = derive_method_stats(dataset)
    headings = re.findall(r"^## \d+\. ([a-z0-9-]+) · ", body, flags=re.MULTILINE)

    assert headings == [expected.method.id for expected in stats]
    for expected in stats:
        section = method_section(body, expected.method.id)
        assert "共同问题：" + expected.method.problem in section
        assert "归并方法：" + expected.method.method in section
        coverage = h3_section(section, "### 覆盖与证据")
        match = re.search(r"来源 (\d+) · 类别 (\d+) · 主张 (\d+)", coverage)
        assert match is not None
        assert int(match.group(1)) == expected.source_count
        assert int(match.group(2)) == expected.group_count
        assert int(match.group(3)) == expected.claim_count
        evidence_match = re.search(r"证据构成：(.+)", coverage)
        assert evidence_match is not None
        assert parse_evidence(evidence_match.group(1)) == {
            tier: count for tier, count in expected.evidence_counts.items() if count
        }


def test_representative_quotes_are_faithful_and_span_all_groups():
    _, _, _, body = read_brief()
    dataset = load_dataset(str(DATA_DIR))
    sources = {source.id: source for source in dataset.sources}

    for expected in derive_method_stats(dataset):
        section = method_section(body, expected.method.id)
        block = h3_section(section, "### 代表说法")
        rows = [line for line in block.splitlines() if line.startswith("| [")]
        assert 2 <= len(rows) <= 6, expected.method.id
        expected_groups = {
            sources[claim.source_id].group.value
            for claim in dataset.claims
            if claim.method_id == expected.method.id
        }

        groups = set()
        for row in rows:
            cells = split_row(row)
            assert len(cells) == 4
            link = re.match(r"\[([^\]]+)\]\(([^)]+)\)", cells[0])
            assert link is not None, row
            source_id, url = link.group(1), link.group(2)
            assert source_id in sources, source_id
            source = sources[source_id]
            assert url == source.url
            assert cells[1] == source.group.value
            assert cells[2] == source.evidence.value
            groups.add(cells[1])
            claims = [
                claim
                for claim in dataset.claims
                if claim.method_id == expected.method.id and claim.source_id == source_id
            ]
            assert claims, (expected.method.id, source_id)
            assert any(
                cells[3] in claim.quote
                or (claim.translation is not None and cells[3] in claim.translation)
                for claim in claims
            ), (expected.method.id, source_id, cells[3])
        assert groups == expected_groups, expected.method.id


def test_required_limits_counterexamples_and_new_methods_appear():
    _, _, _, body = read_brief()

    align_limits = h3_section(method_section(body, "align-goal-before-building"), "### 代价与反例")
    assert "Boris Cherny" in align_limits
    assert "我不和 Claude 做规划" in align_limits

    parallel_limits = h3_section(
        method_section(body, "parallelize-after-boundaries"), "### 代价与反例"
    )
    assert "第二少" in parallel_limits
    assert "19 个来源" in parallel_limits
    assert "23 条主张" in parallel_limits
    assert "sample-multiple-and-select" in parallel_limits

    outcome_limits = h3_section(
        method_section(body, "measure-outcomes-not-usage"), "### 代价与反例"
    )
    assert "Anthropic Claude Dev" in outcome_limits
    assert "回滚率" in outcome_limits
    assert "端到端交付周期" in outcome_limits
    assert "腾讯" in outcome_limits
    assert "自报" in outcome_limits
    assert "未经独立验证" in outcome_limits

    new_methods = h2_section(body, "## 新增 5 条方法与待补图")
    for method_id in NEW_METHOD_IDS:
        assert method_id in new_methods
    assert "待补" in new_methods
    assert "候选新方法未入矩阵" not in body

    reading = h2_section(body, "## 深入阅读")
    assert "(MATRIX.md)" in reading
    assert "(README.md)" in reading

    how_to_read = h2_section(body, "## 怎么读")
    for phrase in ("每个方法一行", "四类来源", "证据分级", "点图看大图"):
        assert phrase in how_to_read


def test_method_card_sections_link_to_existing_generated_cards():
    _, _, _, body = read_brief()
    dataset = load_dataset(str(DATA_DIR))

    for method in dataset.methods:
        section = method_section(body, method.id)
        if method.id not in METHOD_CARD_IDS:
            assert "### 可执行方法卡" not in section
            continue
        assert "### 可执行方法卡" in section
        card_section = h3_section(section, "### 可执行方法卡")
        content_lines = [line.strip() for line in card_section.splitlines() if line.strip()]
        assert content_lines
        assert all(line.startswith("- ") for line in content_lines)
        assert "![" not in card_section
        assert not any(line.startswith("|") for line in content_lines)
        links = re.findall(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)", card_section)
        assert len(links) == 1
        label, target = links[0]
        assert label
        assert target == "docs/method-cards/{}.md".format(method.id)
        assert (REPO_ROOT / target).is_file(), target


def test_method_card_steps_are_traceable_to_card_entries():
    _, _, _, body = read_brief()
    cards = {card.method_id: card for card in load_cards(str(DATA_DIR))}

    for method_id in METHOD_CARD_IDS:
        assert method_id in cards
        card = cards[method_id]
        card_doc = (REPO_ROOT / "docs" / "method-cards" / (method_id + ".md")).read_text(
            encoding="utf-8"
        )
        card_section = h3_section(method_section(body, method_id), "### 可执行方法卡")
        bullets = [
            line.strip()[2:].strip()
            for line in card_section.splitlines()
            if line.strip().startswith("- ")
        ]
        step_bullets = [bullet for bullet in bullets if not re.search(r"\[[^\]]+\]\([^)]+\)", bullet)]
        assert 2 <= len(step_bullets) <= 4, method_id
        assert len(set(step_bullets)) == len(step_bullets)
        entries_by_text = {}
        for entry in card.entries:
            entries_by_text.setdefault(entry.text, []).append(entry)
        for bullet in step_bullets:
            match = re.search(r"（claim `([^`]+)`）$", bullet)
            assert match is not None, bullet
            claim_id = match.group(1)
            text = bullet[: match.start()].strip()
            assert text
            candidates = [
                entry
                for entry in entries_by_text.get(text, [])
                if entry.kind in (EntryKind.STEP, EntryKind.CHECK)
            ]
            assert candidates, (method_id, text)
            matched = [entry for entry in candidates if entry.claim_id == claim_id]
            assert matched, (method_id, text, claim_id)
            entry = matched[0]
            assert text in card_doc
            assert claim_id in card_doc
            assert "**{}**".format(entry.id) in card_doc


def test_source_group_and_evidence_tables_match_data():
    _, _, _, body = read_brief()
    dataset = load_dataset(str(DATA_DIR))
    sources = {source.id: source for source in dataset.sources}
    section = h2_section(body, "## 来源与证据构成")

    group_block = h3_section(section, "### 来源类别")
    group_rows = [line for line in group_block.splitlines() if line.startswith("| ") and not line.startswith("| 类别") and not line.startswith("|---")]
    assert len(group_rows) == 4
    for row in group_rows:
        cells = split_row(row)
        assert len(cells) == 4
        group = cells[0]
        source_count = sum(1 for source in dataset.sources if source.group.value == group)
        claim_count = sum(
            1 for claim in dataset.claims if sources[claim.source_id].group.value == group
        )
        assert int(cells[1]) == source_count
        assert int(cells[2]) == claim_count
        orgs = {source.org for source in dataset.sources if source.group.value == group}
        for org in orgs:
            assert org in cells[3], (group, org)

    evidence_block = h3_section(section, "### 证据分级")
    evidence_rows = [line for line in evidence_block.splitlines() if line.startswith("| ") and not line.startswith("| 分级") and not line.startswith("|---")]
    assert len(evidence_rows) == 4
    for row in evidence_rows:
        cells = split_row(row)
        assert len(cells) == 4
        tier = cells[0]
        source_count = sum(1 for source in dataset.sources if source.evidence.value == tier)
        claim_count = sum(
            1 for claim in dataset.claims if sources[claim.source_id].evidence.value == tier
        )
        assert int(cells[1]) == source_count
        assert int(cells[2]) == claim_count
        assert cells[3]


def test_viewer_entry_and_script_assets():
    html = (REPO_ROOT / "viewer" / "index.html").read_text(encoding="utf-8")
    script = (REPO_ROOT / "viewer" / "viewer.js").read_text(encoding="utf-8")
    styles = (REPO_ROOT / "viewer" / "viewer.css").read_text(encoding="utf-8")

    assert '<base href="/"' in html
    for level in ("1", "2", "3", "all"):
        assert 'data-level="{}"'.format(level) in html
    for mode in ("map", "source"):
        assert 'data-mode="{}"'.format(mode) in html
    assert 'id="fit"' in html
    assert 'id="lightbox"' in html
    assert "/markbrief-core/markbrief-core.js" in script
    assert "MindmapRenderer" in script
    assert "/MATRIX_BRIEF.md" in script
    assert "diagrams/" not in script
    assert "markmap-link" in script
    assert "MutationObserver" in script
    assert "background: #fff" in styles


def test_viewer_script_supports_expandable_linked_markdown():
    script = (REPO_ROOT / "viewer" / "viewer.js").read_text(encoding="utf-8")

    for symbol in ("Transformer", "buildMarkmapOptions", "countTree", "labelOf"):
        assert symbol in script
    assert "renderer.markmap.state.data" in script
    assert "renderer.markmap.setData" in script
    assert (
        "renderer.markmap.setData(renderer.markmap.state.data, { initialExpandLevel: -1 })"
        in script
    )
    assert "initialExpandLevel: -1" in script
    assert "renderer.render(" not in script
    assert "markbrief" in script
    assert "expandHref" in script
    assert "expandPlaceholder: true" in script
    assert "window.location.origin" in script
    assert "decodeURIComponent" in script
    assert "endsWith('.md')" in script
    assert "cache: 'no-store'" in script
    assert "正在读取" in script
    assert "读取失败" in script
    assert "setStatus('读取失败：" in script
    assert "is-error" in script


def test_resolve_core_dist_default_env_and_explicit(tmp_path, monkeypatch):
    root = tmp_path / "home" / "repo"
    root.mkdir(parents=True)
    monkeypatch.delenv("MARKBRIEF_CORE_DIST", raising=False)

    assert resolve_core_dist(root) == (tmp_path / "MarkBriefCore" / "dist").resolve()

    env_dist = tmp_path / "env-dist"
    monkeypatch.setenv("MARKBRIEF_CORE_DIST", str(env_dist))
    assert resolve_core_dist(root) == env_dist.resolve()

    explicit = tmp_path / "cli-dist"
    assert resolve_core_dist(root, str(explicit)) == explicit.resolve()


def test_resolve_preview_path_mapping_and_traversal(tmp_path):
    root, core = make_fake_tree(tmp_path)

    assert resolve_preview_path("/viewer/", root, core) == root.resolve() / "viewer" / "index.html"
    assert resolve_preview_path("/viewer", root, core) == root.resolve() / "viewer" / "index.html"
    assert resolve_preview_path("/", root, core) == root.resolve() / "viewer" / "index.html"
    assert resolve_preview_path("/MATRIX_BRIEF.md?v=1", root, core) == root.resolve() / "MATRIX_BRIEF.md"
    assert resolve_preview_path("/diagrams/x.png", root, core) == root.resolve() / "diagrams" / "x.png"
    assert (
        resolve_preview_path("/markbrief-core/markbrief-core.js", root, core)
        == core.resolve() / "markbrief-core.js"
    )
    assert resolve_preview_path("/markbrief-core/../MATRIX_BRIEF.md", root, core) is None
    assert resolve_preview_path("/markbrief-core/%2e%2e/MATRIX_BRIEF.md", root, core) is None
    assert resolve_preview_path("/../etc/passwd", root, core) is None
    assert resolve_preview_path("/markbrief-core/", root, core) is None
    assert resolve_preview_path("/markbrief-core/../core/markbrief-core.js", root, core) is None


def make_fake_tree(tmp_path):
    root = tmp_path / "repo"
    core = tmp_path / "core"
    (root / "viewer").mkdir(parents=True)
    (root / "viewer" / "index.html").write_text(
        '<!doctype html><base href="/"><div id="viewer-entry"></div>', encoding="utf-8"
    )
    (root / "MATRIX_BRIEF.md").write_text("---\ntitle: Test\n---\n\n# Brief\n", encoding="utf-8")
    (root / "diagrams").mkdir()
    (root / "diagrams" / "x.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    core.mkdir()
    (core / "markbrief-core.js").write_text("export const core = 1\n", encoding="utf-8")
    return root, core


def start_server(root, core):
    server = create_preview_server(port=0, root=root, core_dist=core)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def http_request(port, method, path):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, path)
        response = connection.getresponse()
        body = response.read()
        headers = dict(response.getheaders())
        return response.status, headers, body
    finally:
        connection.close()


def test_preview_server_serves_viewer_markdown_and_core(tmp_path):
    root, core = make_fake_tree(tmp_path)
    server, thread = start_server(root, core)
    try:
        port = server.server_port
        status, headers, body = http_request(port, "GET", "/")
        assert status == 302
        assert headers["Location"] == "/viewer/"

        status, headers, body = http_request(port, "GET", "/viewer/")
        assert status == 200
        assert headers["Content-Type"] == "text/html; charset=utf-8"
        assert b"viewer-entry" in body

        status, headers, body = http_request(port, "GET", "/MATRIX_BRIEF.md")
        assert status == 200
        assert headers["Content-Type"].startswith("text/markdown")
        assert body.startswith(b"---")

        status, headers, body = http_request(port, "GET", "/markbrief-core/markbrief-core.js")
        assert status == 200
        assert headers["Content-Type"] == "text/javascript; charset=utf-8"
        assert b"export const core" in body

        status, headers, body = http_request(port, "GET", "/diagrams/x.png")
        assert status == 200
        assert headers["Content-Type"] == "image/png"

        status, _, body = http_request(port, "HEAD", "/MATRIX_BRIEF.md")
        assert status == 200
        assert body == b""

        status, _, _ = http_request(port, "GET", "/markbrief-core/%2e%2e/MATRIX_BRIEF.md")
        assert status == 404
        status, _, _ = http_request(port, "GET", "/missing")
        assert status == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_preview_server_serves_repo_viewer_entry(tmp_path):
    _, core = make_fake_tree(tmp_path)
    server, thread = start_server(REPO_ROOT, core)
    try:
        status, _, body = http_request(server.server_port, "GET", "/viewer/")
        assert status == 200
        assert b'<base href="/"' in body
        assert b"data-level=\"all\"" in body
        status, headers, body = http_request(server.server_port, "GET", "/MATRIX_BRIEF.md")
        assert status == 200
        assert headers["Content-Type"].startswith("text/markdown")
        assert body == BRIEF_PATH.read_bytes()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_preview_rejects_missing_core_dist(tmp_path):
    root, _ = make_fake_tree(tmp_path)
    missing = tmp_path / "missing-core"

    try:
        create_preview_server(port=0, root=root, core_dist=missing)
    except PreviewError as error:
        assert "MarkBriefCore" in str(error)
    else:
        raise AssertionError("expected PreviewError")


def test_preview_cli_argument_parsing_and_missing_core(capsys, tmp_path):
    args = _build_parser().parse_args(["preview", "--port", "8790", "--core-dist", "/tmp/core"])
    assert args.command == "preview"
    assert args.port == 8790
    assert args.core_dist == "/tmp/core"

    defaults = _build_parser().parse_args(["preview"])
    assert defaults.port == 8781
    assert defaults.core_dist is None

    rc = main(["preview", "--port", "0", "--core-dist", str(tmp_path / "missing")])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "MarkBriefCore" in captured.err
