import re
import subprocess
import sys
from pathlib import Path

from matrix.cards import (
    CardEntry,
    CardStatus,
    Comparison,
    ComparisonDimension,
    EntryKind,
    MethodCard,
    NstackCandidate,
    SharedPoint,
    load_cards,
)
from matrix.cards_render import render_card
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

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
CARDS_FIXTURES = FIXTURES / "cards"
VALID = CARDS_FIXTURES / "valid"
INVALID = CARDS_FIXTURES / "invalid"
OUT_NAME = "verify-inside-loop.md"


def render_valid(trial=None):
    dataset = load_dataset(str(VALID))
    card = load_cards(str(VALID))[0]
    return render_card(card, dataset, trial=trial)


def _between(text, start, end):
    start_index = text.index(start)
    end_index = text.index(end, start_index + len(start))
    return text[start_index:end_index]


def test_valid_fixture_renders_header_sources_claims_and_summary():
    markdown = render_valid()

    expected_parts = [
        "# 方法卡：verify-inside-loop",
        "本页由 `python3 -m matrix cards build` 从 `data/method_cards/` 生成",
        "## 概要",
        "**方法 id**：`verify-inside-loop`",
        "**状态**：草稿（`draft`）",
        "**共同问题**：生成结果无法确认是否真的可用。",
        "**归并方法**：让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，再交给人审。",
        "**覆盖**：来源 3 · 类别 1 · 条目 4",
        "## 来源与原文",
        "### card-source-a",
        "**标题**：示例来源 card-source-a",
        "**组织**：Example Org",
        "**作者**：未提供",
        "**类别**：`ai-vendor`",
        "**证据分级**：`first-party`",
        "**链接**：https://example.com/card-source-a",
        "**主张**：`card-claim-a`",
        "**原文**：先定义可量化的验收目标，再让 agent 动手。",
        "**译文**：先锁定可量化的验收标准，再让 agent 开始工作。",
        "**引用方式**：`direct`",
        "**定位**：第 1 节",
        "**主张**：`card-claim-b`",
        "**原文**：测试通过、构建通过、截图一致才算完成。",
        "**链接**：https://example.com/card-source-b",
        "**主张**：`card-claim-c`",
        "**原文**：失败时先修正再重跑同一检查。",
        "**链接**：https://example.com/card-source-c",
    ]
    for part in expected_parts:
        assert part in markdown
    assert markdown.count("**译文**") == 1
    assert markdown.index("### card-source-a") < markdown.index("### card-source-b") < markdown.index("### card-source-c")
    source_a = _between(markdown, "### card-source-a", "### card-source-b")
    assert "card-claim-a" in source_a
    assert "card-claim-b" not in source_a


def test_card_meta_list_sits_under_summary_heading():
    markdown = render_valid()
    generator_line = (
        "本页由 `python3 -m matrix cards build` 从 `data/method_cards/` 生成，请勿手工编辑。"
    )
    summary_index = markdown.index("## 概要")

    assert markdown.index(generator_line) < summary_index
    assert "**方法 id**" not in markdown[:summary_index]
    summary = _between(markdown, "## 概要", "## 来源与原文")
    labels = ("方法 id", "状态", "共同问题", "归并方法", "覆盖")
    positions = [summary.index(f"**{label}**") for label in labels]
    assert positions == sorted(positions)
    assert summary.count("\n- ") == len(labels)
    assert markdown.index("## 来源与原文") < markdown.index("## 可执行条目")


def test_valid_fixture_groups_entries_by_kind_with_traceability():
    markdown = render_valid()

    headings = ["### step", "### prompt", "### check", "### failure_signal"]
    indices = [markdown.index(heading) for heading in headings]
    assert indices == sorted(indices)

    step = _between(markdown, "### step", "### prompt")
    assert "**entry-step-a**：先写下可验证的量化目标。" in step
    assert "**claim_id**：`card-claim-a`" in step
    assert "**来源**：`card-source-a`" in step
    assert "**定位**：第 1 节" in step
    assert "entry-prompt-b" not in step

    prompt = _between(markdown, "### prompt", "### check")
    assert "**entry-prompt-b**：用测试、构建和截图作为完成信号。" in prompt
    assert "**claim_id**：`card-claim-b`" in prompt
    assert "**来源**：`card-source-b`" in prompt
    assert "**定位**：第 2 节" in prompt

    check = _between(markdown, "### check", "### failure_signal")
    assert "**entry-check-c**：失败后修正并重跑同一检查。" in check
    assert "**claim_id**：`card-claim-c`" in check
    assert "**来源**：`card-source-c`" in check

    failure = markdown[markdown.index("### failure_signal") :]
    assert "**entry-failure-a**：没有量化目标就开工。" in failure
    assert "**claim_id**：`card-claim-a`" in failure
    assert "**来源**：`card-source-a`" in failure
    assert "**定位**：第 1 节" in failure


def test_valid_fixture_renders_shared_points_comparisons_and_nstack():
    markdown = render_valid()

    shared = _between(markdown, "## 共同点", "## 对比")
    assert "完成由可观察的检查结果决定。" in shared
    assert "**claim_ids**：`card-claim-a`, `card-claim-b`" in shared

    comparisons = _between(markdown, "## 对比", "## nstack 候选")
    assert "| 维度 | 差异 | claim_ids |" in comparisons
    assert "| `completion_judge` | 来源 A 用可量化目标，来源 B 用测试与截图。 | `card-claim-a`, `card-claim-b` |" in comparisons
    assert "| `loop_mechanism` | 来源 C 强调失败后重跑同一检查。 | `card-claim-c` |" in comparisons

    nstack = markdown[markdown.index("## nstack 候选") :]
    assert "**目标路径**：`skills/principle-prove-it-works/SKILL.md`" in nstack
    assert "**改动**：增加循环内验证小节。" in nstack
    assert "**验证**：用测试命令与截图检查核对目标达成。" in nstack
    assert "```\n1. 写下可量化目标；2. 跑检查；3. 失败修正后重跑。\n```" in nstack


def test_trial_block_renders_present_keys_only():
    trial = {
        "verdict": "VERIFIED",
        "report": "docs/trials/verify-inside-loop-trial.md",
        "sample": 45,
        "arms": ["baseline", "method", "sham"],
        "cost_usd": 12.5,
        "notes": "说明 | 带竖线",
        "limitations": ["样本有限", "单模型"],
    }
    markdown = render_valid(trial=trial)

    trial_block = markdown[markdown.index("## Trial 结果") :]
    assert "**verdict**：VERIFIED" in trial_block
    assert "**report**：docs/trials/verify-inside-loop-trial.md" in trial_block
    assert "**sample**：45" in trial_block
    assert '**arms**：["baseline", "method", "sham"]' in trial_block
    assert "**cost_usd**：12.5" in trial_block
    assert "**notes**：说明 \\| 带竖线" in trial_block
    assert '**limitations**：["样本有限", "单模型"]' in trial_block
    assert markdown.index("## Trial 结果") > markdown.index("## nstack 候选")

    assert "## Trial 结果" not in render_valid()

    partial = render_valid(trial={"verdict": "NOT VERIFIED"})
    assert "## Trial 结果" in partial
    assert "**verdict**：NOT VERIFIED" in partial
    assert "**report**" not in partial


def test_escaping_covers_inline_text_tables_and_nested_fences():
    method = Method("m-pipe", "问题 | 竖线\n第二行", "方法 | 竖线\n第二行")
    source = Source(
        id="s-pipe",
        group=SourceGroup.KOL,
        org="组织 | 竖线",
        author="作者 | 竖线\n第二行",
        title="标题 | 竖线",
        url="https://example.com/s-pipe",
        format=SourceFormat.ARTICLE,
        evidence=Evidence.FIRST_PARTY,
        published=None,
        accessed="2026-12-24",
        note=None,
    )
    claims = (
        Claim(
            id="c-one",
            source_id="s-pipe",
            method_id="m-pipe",
            quote="原话 | 竖线\n第二行",
            quote_kind=QuoteKind.DIRECT,
            translation="译文 | 竖线\n第二行",
            locator="第 1 节 | 定位\n第二行",
            meaning="含义。",
            applies_when="条件。",
            limits="代价。",
        ),
        Claim(
            id="c-two",
            source_id="s-pipe",
            method_id="m-pipe",
            quote="第二条原话。",
            quote_kind=QuoteKind.DIRECT,
            translation=None,
            locator="第 2 节",
            meaning="含义。",
            applies_when="条件。",
            limits="代价。",
        ),
    )
    dataset = Dataset(methods=(method,), sources=(source,), claims=claims)
    entries = tuple(
        CardEntry(f"e-{kind.value}", "c-one", kind, f"文本 {kind.value} | 竖线\n第二行")
        for kind in EntryKind
    )
    card = MethodCard(
        schema_version=1,
        method_id="m-pipe",
        status=CardStatus.TRIAL_BACKED,
        nstack_candidate=NstackCandidate(
            target_path="skills/example | path\nSKILL.md",
            change="改动 | 竖线\n第二行",
            snippet="line one | pipe\nline two\n``` nested",
            verification="验证 | 竖线\n第二行",
        ),
        entries=entries,
        shared_points=(SharedPoint("共同点 | 竖线\n第二行", ("c-one", "c-two")),),
        comparisons=(
            Comparison(ComparisonDimension.EVIDENCE_GRADE, "先写证据 | 竖线\n第二行", ("c-two",)),
            Comparison(ComparisonDimension.COMPLETION_JUDGE, "后写完成 | 竖线\n第二行", ("c-one", "c-two")),
        ),
        source_ids=("s-pipe",),
        path="card.yaml",
    )

    markdown = render_card(card, dataset)

    assert "**状态**：试验支撑（`trial-backed`）" in markdown
    assert "**共同问题**：问题 \\| 竖线 第二行" in markdown
    assert "**归并方法**：方法 \\| 竖线 第二行" in markdown
    assert "**标题**：标题 \\| 竖线" in markdown
    assert "**组织**：组织 \\| 竖线" in markdown
    assert "**作者**：作者 \\| 竖线 第二行" in markdown
    assert "**原文**：原话 \\| 竖线 第二行" in markdown
    assert "**译文**：译文 \\| 竖线 第二行" in markdown
    assert "**定位**：第 1 节 \\| 定位 第二行" in markdown
    assert "问题 | 竖线" not in markdown
    assert "原话 | 竖线" not in markdown
    assert "共同点 \\| 竖线 第二行" in markdown

    kind_headings = [f"### {kind.value}" for kind in EntryKind]
    kind_indices = [markdown.index(heading) for heading in kind_headings]
    assert kind_indices == sorted(kind_indices)
    for kind in EntryKind:
        assert f"**e-{kind.value}**：文本 {kind.value} \\| 竖线 第二行" in markdown

    assert "**目标路径**：`skills/example \\| path SKILL.md`" in markdown
    assert "**改动**：改动 \\| 竖线 第二行" in markdown
    assert "**验证**：验证 \\| 竖线 第二行" in markdown
    assert "````\nline one | pipe\nline two\n``` nested\n````" in markdown

    comparisons = _between(markdown, "## 对比", "## nstack 候选")
    assert comparisons.index("completion_judge") < comparisons.index("evidence_grade")
    assert "后写完成 \\| 竖线 第二行" in comparisons
    assert "先写证据 \\| 竖线 第二行" in comparisons
    table_lines = [line for line in comparisons.splitlines() if line.startswith("|")]
    assert len(table_lines) == 4
    for line in table_lines:
        assert len(re.findall(r"(?<!\\)\|", line)) == 4


def test_render_is_byte_for_byte_reproducible(tmp_path):
    first = render_valid().encode("utf-8")
    second = render_valid().encode("utf-8")
    out_a = tmp_path / "a"
    out_b = tmp_path / "b"

    assert first == second
    assert main(["cards", "build", "--data", str(VALID), "--out", str(out_a)]) == 0
    assert main(["cards", "build", "--data", str(VALID), "--out", str(out_b)]) == 0
    assert (out_a / OUT_NAME).read_bytes() == (out_b / OUT_NAME).read_bytes() == first


def test_cards_build_writes_file_and_check_detects_tampering(tmp_path, capsys):
    out = tmp_path / "docs" / "method-cards"
    rc = main(["cards", "build", "--data", str(VALID), "--out", str(out)])
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.err == ""
    assert "已生成 1 张方法卡" in captured.out
    target = out / OUT_NAME
    assert target.read_bytes() == render_valid().encode("utf-8")

    capsys.readouterr()
    rc = main(["cards", "build", "--check", "--data", str(VALID), "--out", str(out)])
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.err == ""
    assert "一致" in captured.out

    original = target.read_bytes()
    target.write_bytes(original + b"\n")
    capsys.readouterr()
    rc = main(["cards", "build", "--check", "--data", str(VALID), "--out", str(out)])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "不一致" in captured.err
    assert str(target) in captured.err
    assert target.read_bytes() == original + b"\n"


def test_cards_build_defaults_to_docs_method_cards(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    rc = main(["cards", "build", "--data", str(VALID)])
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.err == ""
    target = tmp_path / "docs" / "method-cards" / OUT_NAME
    assert target.read_text(encoding="utf-8") == render_valid()


def test_cards_check_fails_when_file_missing(tmp_path, capsys):
    out = tmp_path / "cards"
    rc = main(["cards", "build", "--check", "--data", str(VALID), "--out", str(out)])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert str(out / OUT_NAME) in captured.err
    assert not (out / OUT_NAME).exists()


def test_cards_build_with_zero_cards_exits_zero(tmp_path, capsys):
    out = tmp_path / "cards"
    rc = main(["cards", "build", "--data", str(FIXTURES / "minimal"), "--out", str(out)])
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.err == ""
    assert "没有方法卡" in captured.out
    assert not out.exists() or not any(out.iterdir())

    capsys.readouterr()
    rc = main(["cards", "build", "--check", "--data", str(FIXTURES / "minimal"), "--out", str(out)])
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.err == ""
    assert "没有方法卡" in captured.out


def test_cards_build_validates_before_writing(tmp_path, capsys):
    out = tmp_path / "cards"
    rc = main(
        [
            "cards",
            "build",
            "--data",
            str(INVALID / "entry-missing-claim"),
            "--out",
            str(out),
        ]
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "entry-missing" in captured.err
    assert not out.exists()


def test_module_cards_build_and_check_from_repo_root(tmp_path):
    out = tmp_path / "cards"
    build = subprocess.run(
        [sys.executable, "-m", "matrix", "cards", "build", "--data", str(VALID), "--out", str(out)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0
    assert build.stderr == ""
    assert (out / OUT_NAME).read_bytes() == render_valid().encode("utf-8")

    check = subprocess.run(
        [sys.executable, "-m", "matrix", "cards", "build", "--check", "--data", str(VALID), "--out", str(out)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert check.returncode == 0
    assert check.stderr == ""
    assert "一致" in check.stdout
