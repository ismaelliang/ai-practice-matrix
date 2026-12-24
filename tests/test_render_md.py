import re
import subprocess
import sys
from pathlib import Path

from matrix.cli import main
from matrix.loader import load_dataset
from matrix.model import (
    Claim,
    Dataset,
    Evidence,
    Method,
    QuoteKind,
    Source,
    SourceFormat,
    SourceGroup,
)
from matrix.render_md import render_markdown

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
FIXTURES = Path(__file__).parent / "fixtures"
MINIMAL = FIXTURES / "minimal"
PARAPHRASE = FIXTURES / "paraphrase"


def make_method(method_id, problem=None, method=None):
    return Method(method_id, problem or f"问题 {method_id}", method or f"方法 {method_id}")


def make_source(source_id, group, evidence, title=None):
    return Source(
        id=source_id,
        group=group,
        org="Example Org",
        author=None,
        title=title or f"来源 {source_id}",
        url=f"https://example.com/{source_id}",
        format=SourceFormat.ARTICLE,
        evidence=evidence,
        published=None,
        accessed="2026-12-24",
        note=None,
    )


def make_claim(
    claim_id,
    source_id,
    method_id,
    quote,
    quote_kind=QuoteKind.DIRECT,
    translation=None,
    locator="第 1 节",
):
    return Claim(
        id=claim_id,
        source_id=source_id,
        method_id=method_id,
        quote=quote,
        quote_kind=quote_kind,
        translation=translation,
        locator=locator,
        meaning=f"含义 {claim_id}",
        applies_when=f"条件 {claim_id}",
        limits=f"代价 {claim_id}",
    )


def test_minimal_render_shows_all_claim_fields():
    markdown = render_markdown(load_dataset(str(MINIMAL)))

    expected_parts = [
        "# AI 实践矩阵",
        "样本的覆盖情况，不是全行业统计",
        "| 共同问题 | 归并方法 | 来源覆盖 | 证据构成 |",
        "## 1. align-goal-before-building",
        "**共同问题**：Agent 不清楚要做什么，容易直接写偏。",
        "**归并方法**：先对齐目标再动手",
        "**来源覆盖**：来源 1 · 类别 1 · 主张 1",
        "**证据构成**：first-party 1",
        "### kol",
        "**原话**（直接引语）：先写清验收条件，再让 Agent 动手。",
        "**来源**：[示例来源](https://example.com/example-article)",
        "**定位**：第 1 节",
        "**证据分级**：`first-party`",
        "**含义**：动手前先定义可验收的目标。",
        "**适用条件**：任务目标模糊、容易写偏时。",
        "**代价**：目标本身不清楚时，先与需求方对齐。",
    ]
    for part in expected_parts:
        assert part in markdown
    assert "译文" not in markdown
    assert "转述" not in markdown


def test_paraphrase_marker_translation_and_missing_locator():
    markdown = render_markdown(load_dataset(str(PARAPHRASE)))

    assert "**原话**（转述）：You should run the tests and fix failures before handing anything over." in markdown
    assert "**译文**：交付前自己跑测试并修正失败。" in markdown
    assert "**定位**：未提供" in markdown
    assert "**证据分级**：`secondary`" in markdown
    assert "https://example.com/paraphrase-video" in markdown
    assert "暂无主张的来源" not in markdown
    assert markdown.count("（转述）") == 1


def test_table_pipes_and_multiline_text_are_escaped():
    dataset = Dataset(
        methods=(make_method("m-one", problem="问题 | 竖线", method="方法 | 竖线"),),
        sources=(make_source("s-one", SourceGroup.KOL, Evidence.FIRST_PARTY, title="来源 | 竖线"),),
        claims=(make_claim("c-one", "s-one", "m-one", quote="原话 | 竖线\n第二行"),),
    )

    markdown = render_markdown(dataset)

    assert "问题 \\| 竖线" in markdown
    assert "方法 \\| 竖线" in markdown
    assert "来源 \\| 竖线" in markdown
    assert "原话 \\| 竖线 第二行" in markdown
    assert "问题 | 竖线" not in markdown
    table_lines = [line for line in markdown.splitlines() if line.startswith("|")]
    assert len(table_lines) == 3
    for line in table_lines:
        assert len(re.findall(r"(?<!\\)\|", line)) == 5


def test_groups_order_claims_and_overview_rows():
    dataset = Dataset(
        methods=(
            make_method("m-few"),
            make_method("m-many"),
        ),
        sources=(
            make_source("s-kol", SourceGroup.KOL, Evidence.FIRST_PARTY),
            make_source("s-ai", SourceGroup.AI_VENDOR, Evidence.COMPANY_OFFICIAL),
        ),
        claims=(
            make_claim("c-kol", "s-kol", "m-many", "kol 引文"),
            make_claim("c-ai-1", "s-ai", "m-many", "ai 第一句"),
            make_claim("c-ai-2", "s-ai", "m-many", "ai 第二句"),
            make_claim("c-few", "s-kol", "m-few", "few 引文"),
        ),
    )

    markdown = render_markdown(dataset)

    overview_lines = [line for line in markdown.splitlines() if line.startswith("|")]
    assert len(overview_lines) == 4
    assert "问题 m-many" in overview_lines[2]
    assert "来源 2 · 类别 2 · 主张 3" in overview_lines[2]
    assert "first-party 1 · company-official 2" in overview_lines[2]
    assert "问题 m-few" in overview_lines[3]
    assert "来源 1 · 类别 1 · 主张 1" in overview_lines[3]
    assert "first-party 1" in overview_lines[3]

    assert markdown.index("## 1. m-many") < markdown.index("## 2. m-few")
    assert markdown.index("### ai-vendor") < markdown.index("### kol")
    assert markdown.index("ai 第一句") < markdown.index("ai 第二句") < markdown.index("kol 引文") < markdown.index("few 引文")


def test_method_without_claims_renders_empty_state():
    dataset = Dataset(
        methods=(make_method("m-empty"),),
        sources=(make_source("s-one", SourceGroup.KOL, Evidence.FIRST_PARTY),),
        claims=(),
    )

    markdown = render_markdown(dataset)

    assert "来源 0 · 类别 0 · 主张 0" in markdown
    assert "**证据构成**：无" in markdown
    assert "暂无来源主张。" in markdown


def test_render_is_byte_for_byte_reproducible(tmp_path):
    first = render_markdown(load_dataset(str(DATA_DIR))).encode("utf-8")
    second = render_markdown(load_dataset(str(DATA_DIR))).encode("utf-8")
    out_a = tmp_path / "a.md"
    out_b = tmp_path / "b.md"

    assert first == second
    assert main(["build", "--data", str(DATA_DIR), "--out", str(out_a), "--html-out", str(tmp_path / "a.html")]) == 0
    assert main(["build", "--data", str(DATA_DIR), "--out", str(out_b), "--html-out", str(tmp_path / "b.html")]) == 0
    assert out_a.read_bytes() == out_b.read_bytes() == first


def test_build_writes_markdown(tmp_path):
    out = tmp_path / "MATRIX.md"

    rc = main(["build", "--data", str(MINIMAL), "--out", str(out), "--html-out", str(tmp_path / "index.html")])

    assert rc == 0
    assert out.read_bytes() == render_markdown(load_dataset(str(MINIMAL))).encode("utf-8")


def test_build_check_accepts_match_and_rejects_tampering(tmp_path, capsys):
    out = tmp_path / "MATRIX.md"
    assert main(["build", "--data", str(MINIMAL), "--out", str(out), "--html-out", str(tmp_path / "index.html")]) == 0
    capsys.readouterr()

    assert main(["build", "--check", "--data", str(MINIMAL), "--out", str(out)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""

    original = out.read_bytes()
    out.write_bytes(original + b"\n")
    capsys.readouterr()

    rc = main(["build", "--check", "--data", str(MINIMAL), "--out", str(out)])

    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "不一致" in captured.err
    assert out.read_bytes() == original + b"\n"


def test_build_check_fails_when_output_missing(tmp_path, capsys):
    out = tmp_path / "missing.md"

    rc = main(["build", "--check", "--data", str(MINIMAL), "--out", str(out)])

    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert captured.err != ""
    assert not out.exists()


def test_build_reports_invalid_data_without_writing(tmp_path, capsys):
    out = tmp_path / "MATRIX.md"

    rc = main(["build", "--data", str(FIXTURES / "invalid" / "bad-url"), "--out", str(out), "--html-out", str(tmp_path / "index.html")])

    captured = capsys.readouterr()
    assert rc == 1
    assert "source-bad-url" in captured.err
    assert not out.exists()


def test_repo_matrix_matches_current_data():
    dataset = load_dataset(str(DATA_DIR))
    rendered = render_markdown(dataset)

    assert (REPO_ROOT / "MATRIX.md").read_bytes() == rendered.encode("utf-8")
    assert len(re.findall(r"^## ", rendered, flags=re.MULTILINE)) == 6
    assert len([line for line in rendered.splitlines() if line.startswith("|")]) == 8


def test_module_build_check_from_repo_root():
    proc = subprocess.run(
        [sys.executable, "-m", "matrix", "build", "--check"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert proc.stderr == ""
