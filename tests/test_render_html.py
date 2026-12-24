import html as html_lib
import re
from pathlib import Path

from matrix.cli import main
from matrix.derive import derive_method_stats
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
from matrix.render_html import render_html
from matrix.render_md import render_markdown

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
FIXTURES = Path(__file__).parent / "fixtures"
MINIMAL = FIXTURES / "minimal"
PARAPHRASE = FIXTURES / "paraphrase"

CARD_RE = re.compile(
    r'<article class="method-card" data-method-card data-method-id="([^"]+)">(.*?)</article>',
    re.S,
)
DETAIL_RE = re.compile(r'<section class="method-detail"[^>]*>(.*?)</section>', re.S)
BLOCK_RE = re.compile(r'(<div class="source-block".*?</ul>\s*</div>)', re.S)
CLAIM_RE = re.compile(r'<li class="claim" data-claim data-claim-id="[^"]+">(.*?)</li>', re.S)


def escape(value):
    return html_lib.escape(value, quote=True)


def make_method(method_id, problem=None, method=None):
    return Method(method_id, problem or f"问题 {method_id}", method or f"方法 {method_id}")


def make_source(source_id, group, evidence, title=None, url=None, author=None, accessed="2026-12-24"):
    return Source(
        id=source_id,
        group=group,
        org="Example Org",
        author=author,
        title=title or f"来源 {source_id}",
        url=url or f"https://example.com/{source_id}",
        format=SourceFormat.ARTICLE,
        evidence=evidence,
        published=None,
        accessed=accessed,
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
    meaning="含义文本",
    applies_when="适用条件文本",
    limits="代价文本",
):
    return Claim(
        id=claim_id,
        source_id=source_id,
        method_id=method_id,
        quote=quote,
        quote_kind=quote_kind,
        translation=translation,
        locator=locator,
        meaning=meaning,
        applies_when=applies_when,
        limits=limits,
    )


def card_map(page):
    return dict(CARD_RE.findall(page))


def detail_of(card_chunk):
    match = DETAIL_RE.search(card_chunk)
    assert match is not None
    return match.group(1)


def coverage_text(stats):
    return f"来源 {stats.source_count} · 类别 {stats.group_count} · 主张 {stats.claim_count}"


def evidence_text(stats):
    parts = [
        f"{tier.value} {stats.evidence_counts.get(tier.value, 0)}"
        for tier in Evidence
        if stats.evidence_counts.get(tier.value, 0) > 0
    ]
    return " · ".join(parts) if parts else "无"


def test_every_method_has_card_in_derived_order_with_stats():
    dataset = load_dataset(str(DATA_DIR))
    page = render_html(dataset)
    found = CARD_RE.findall(page)
    expected = derive_method_stats(dataset)

    assert [method_id for method_id, _ in found] == [stats.method.id for stats in expected]
    assert len(found) == len(dataset.methods) == 6
    assert "<h1>AI 实践矩阵</h1>" in page
    assert (
        f"{len(dataset.methods)} 个方法 · {len(dataset.sources)} 个来源 · {len(dataset.claims)} 条主张"
        in page
    )
    for index, (stats, (_, chunk)) in enumerate(zip(expected, found), 1):
        assert escape(stats.method.problem) in chunk
        assert escape(stats.method.method) in chunk
        assert f'<dt>共同问题</dt><dd>{escape(stats.method.problem)}</dd>' in chunk
        assert f'<dt>归并方法</dt><dd>{escape(stats.method.method)}</dd>' in chunk
        assert f"来源覆盖：{escape(coverage_text(stats))}" in chunk
        assert f"证据构成：{escape(evidence_text(stats))}" in chunk
        assert f'<span class="method-index">{index}</span>' in chunk
        assert 'aria-expanded="false"' in chunk
        assert f'aria-controls="method-detail-{index}"' in chunk
        assert f'<section class="method-detail" id="method-detail-{index}"' in chunk
        assert detail_of(chunk).strip() != ""

    assert len(CARD_RE.findall(render_html(load_dataset(str(MINIMAL))))) == 1


def test_html_special_characters_are_escaped():
    dataset = Dataset(
        methods=(make_method("m-one", problem='问题 <script>alert("p")</script>', method="方法 <b>粗体</b> & 符号"),),
        sources=(
            make_source(
                "s-one",
                SourceGroup.KOL,
                Evidence.FIRST_PARTY,
                title='来源 <script>alert("t")</script> "引号"',
                url="https://example.com/a?x=1&y=2",
                author='作者 <img src=x onerror="alert(1)">',
            ),
        ),
        claims=(make_claim("c-one", "s-one", "m-one", quote='原话 <script>alert("q")</script> & "双引号"'),),
    )

    page = render_html(dataset)

    assert "<script>alert" not in page
    assert "&lt;script&gt;alert(&quot;q&quot;)&lt;/script&gt;" in page
    assert "&lt;script&gt;alert(&quot;t&quot;)&lt;/script&gt;" in page
    assert "&lt;script&gt;alert(&quot;p&quot;)&lt;/script&gt;" in page
    assert "&lt;b&gt;粗体&lt;/b&gt; &amp; 符号" in page
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in page
    assert "https://example.com/a?x=1&amp;y=2" in page
    assert "<img" not in page
    assert page.count("<script>") == 1
    assert page.count("</script>") == 1


def test_page_loads_no_external_resources():
    dataset = load_dataset(str(DATA_DIR))
    page = render_html(dataset)

    assert "src=" not in page
    assert "<link" not in page
    assert "@import" not in page
    assert page.count("<style>") == 1
    assert page.count("<script>") == 1

    sources_by_id = {source.id: source for source in dataset.sources}
    referenced_urls = {sources_by_id[claim.source_id].url for claim in dataset.claims}
    hrefs = [html_lib.unescape(value) for value in re.findall(r'href="([^"]+)"', page)]
    assert hrefs
    assert set(hrefs) == referenced_urls
    assert all(url.startswith(("http://", "https://")) for url in hrefs)

    anchors = re.findall(r"<a [^>]*>", page)
    assert anchors
    for anchor in anchors:
        assert 'target="_blank"' in anchor
        assert 'rel="noopener"' in anchor


def test_filter_controls_and_empty_state_present():
    page = render_html(load_dataset(str(DATA_DIR)))

    assert '<label for="search">搜索</label>' in page
    assert '<input type="search" id="search"' in page
    group_boxes = re.findall(
        r'<input type="checkbox" id="group-([^"]+)" value="([^"]+)" data-filter-group>',
        page,
    )
    assert group_boxes == [(group.value, group.value) for group in SourceGroup]
    evidence_boxes = re.findall(
        r'<input type="checkbox" id="evidence-([^"]+)" value="([^"]+)" data-filter-evidence>',
        page,
    )
    assert evidence_boxes == [(tier.value, tier.value) for tier in Evidence]
    for value in [group.value for group in SourceGroup]:
        assert f'<label for="group-{value}">' in page
    for value in [tier.value for tier in Evidence]:
        assert f'<label for="evidence-{value}">' in page

    assert '<button type="button" id="clear-filters">清空筛选</button>' in page
    assert 'id="result-status"' in page
    assert 'aria-live="polite"' in page
    assert re.search(r'<p id="empty-state" class="empty-state" hidden>[^<]*没有匹配[^<]*</p>', page)

    buttons = re.findall(
        r'<button type="button" class="expand-button" aria-expanded="false" '
        r'aria-controls="([^"]+)" data-expand>',
        page,
    )
    assert buttons == [f"method-detail-{index}" for index in range(1, 7)]


def test_all_quotes_and_source_links_are_inside_expandable_details():
    dataset = load_dataset(str(DATA_DIR))
    sources = {source.id: source for source in dataset.sources}
    url_to_source = {source.url: source for source in dataset.sources}
    page = render_html(dataset)
    by_method = card_map(page)
    ordered = derive_method_stats(dataset)
    assert [stats.method.id for stats in ordered] == list(by_method.keys())

    total_claims = 0
    for stats in ordered:
        method_id = stats.method.id
        chunk = by_method[method_id]
        detail = detail_of(chunk)
        method_claims = [claim for claim in dataset.claims if claim.method_id == method_id]

        expected_source_order = []
        expected_counts = {}
        for group in SourceGroup:
            for claim in method_claims:
                source = sources[claim.source_id]
                if source.group is group:
                    if source.id not in expected_counts:
                        expected_source_order.append(source.id)
                        expected_counts[source.id] = 0
                    expected_counts[source.id] += 1

        blocks = BLOCK_RE.findall(detail)
        assert len(blocks) == len(expected_source_order)
        observed_source_order = []
        observed_evidence = []
        for block_header, block in zip(
            re.findall(r'<div class="source-block" [^>]*>', detail), blocks
        ):
            group_match = re.search(r'data-group="([^"]+)"', block_header)
            evidence_match = re.search(r'data-evidence="([^"]+)"', block_header)
            assert group_match is not None
            assert evidence_match is not None
            link_match = re.search(
                r'<a href="([^"]+)" target="_blank" rel="noopener">([^<]+)</a>', block
            )
            assert link_match is not None
            source_url = html_lib.unescape(link_match.group(1))
            source = url_to_source[source_url]
            observed_source_order.append(source.id)
            observed_evidence.append(source.evidence.value)
            assert html_lib.unescape(link_match.group(2)) == source.title
            assert group_match.group(1) == source.group.value
            assert evidence_match.group(1) == source.evidence.value
            assert f'<code class="v">{escape(source.evidence.value)}</code>' in block
            assert escape(source.accessed) in block
            assert escape(source.title) in block
            assert f'<p class="source-url">{escape(source.url)}</p>' in block
            assert source.url in html_lib.unescape(block)
            claim_chunks = CLAIM_RE.findall(block)
            assert len(claim_chunks) == expected_counts[source.id]
        assert observed_source_order == expected_source_order
        assert observed_evidence == [sources[source_id].evidence.value for source_id in expected_source_order]

        claim_chunks = CLAIM_RE.findall(detail)
        assert len(claim_chunks) == len(method_claims)
        for claim in method_claims:
            source = sources[claim.source_id]
            assert escape(claim.quote) in detail
            assert escape(claim.meaning) in detail
            assert escape(claim.applies_when) in detail
            assert escape(claim.limits) in detail
            if claim.translation is not None:
                assert f"<dt>译文</dt><dd>{escape(claim.translation)}</dd>" in detail
            if claim.locator is not None:
                assert f"<dt>定位</dt><dd>{escape(claim.locator)}</dd>" in detail
            assert escape(source.title) in detail
            assert source.url in html_lib.unescape(detail)
        total_claims += len(claim_chunks)

    assert total_claims == len(dataset.claims) == 152


def test_claim_fields_and_paraphrase_markers():
    dataset = Dataset(
        methods=(make_method("m-one"),),
        sources=(
            make_source("s-direct", SourceGroup.KOL, Evidence.FIRST_PARTY),
            make_source("s-paraphrase", SourceGroup.CHINA_COMPANY, Evidence.SECONDARY, author="作者甲"),
        ),
        claims=(
            make_claim(
                "c-direct",
                "s-direct",
                "m-one",
                "Direct quote.",
                translation="直接译文。",
                locator="第 2 节",
            ),
            make_claim(
                "c-paraphrase",
                "s-paraphrase",
                "m-one",
                "Paraphrased quote.",
                quote_kind=QuoteKind.PARAPHRASE,
                locator=None,
            ),
        ),
    )

    page = render_html(dataset)
    detail = detail_of(card_map(page)["m-one"])

    assert '<em class="kind">直接引语</em> Direct quote.' in detail
    assert '<em class="kind p">转述</em> Paraphrased quote.' in detail
    assert detail.count(">转述</em>") == 1
    assert '<dt>译文</dt><dd>直接译文。</dd>' in detail
    assert detail.count("<dt>译文</dt>") == 1
    assert '<dt>定位</dt><dd>第 2 节</dd>' in detail
    assert '<dt>定位</dt><dd class="none">未提供</dd>' in detail
    assert '<span class="v">作者甲</span>' in detail
    assert '<code class="v">secondary</code>' in detail
    assert "直接引语" in detail


def test_minimal_fixture_renders_direct_claim_without_paraphrase_marker():
    page = render_html(load_dataset(str(MINIMAL)))

    assert "先写清验收条件，再让 Agent 动手。" in page
    assert "动手前先定义可验收的目标。" in page
    assert "任务目标模糊、容易写偏时。" in page
    assert "目标本身不清楚时，先与需求方对齐。" in page
    assert "https://example.com/example-article" in page
    assert '<em class="kind">直接引语</em>' in page
    assert '<em class="kind p">转述</em>' not in page
    assert "<dt>译文</dt>" not in page
    assert "未提供" not in page


def test_method_without_claims_has_card_and_empty_detail():
    dataset = Dataset(
        methods=(make_method("m-empty"), make_method("m-one")),
        sources=(make_source("s-one", SourceGroup.KOL, Evidence.FIRST_PARTY),),
        claims=(make_claim("c-one", "s-one", "m-one", "引文。"),),
    )

    page = render_html(dataset)
    by_method = card_map(page)

    assert set(by_method) == {"m-empty", "m-one"}
    assert "来源覆盖：来源 0 · 类别 0 · 主张 0" in by_method["m-empty"]
    assert "证据构成：无" in by_method["m-empty"]
    assert "暂无来源主张。" in detail_of(by_method["m-empty"])
    assert "data-source-block" not in by_method["m-empty"]
    assert "data-claim" not in by_method["m-empty"]


def test_render_is_byte_for_byte_reproducible():
    first = render_html(load_dataset(str(DATA_DIR))).encode("utf-8")
    second = render_html(load_dataset(str(DATA_DIR))).encode("utf-8")

    assert first == second


def test_build_writes_markdown_and_html_with_explicit_paths(tmp_path, capsys):
    markdown_out = tmp_path / "MATRIX.md"
    html_out = tmp_path / "site" / "index.html"

    rc = main(
        ["build", "--data", str(MINIMAL), "--out", str(markdown_out), "--html-out", str(html_out)]
    )
    captured = capsys.readouterr()

    dataset = load_dataset(str(MINIMAL))
    assert rc == 0
    assert captured.err == ""
    assert markdown_out.read_bytes() == render_markdown(dataset).encode("utf-8")
    assert html_out.read_bytes() == render_html(dataset).encode("utf-8")
    assert f"已生成 {markdown_out}" in captured.out
    assert f"已生成 {html_out}" in captured.out


def test_build_default_paths_write_matrix_and_dist_index(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    rc = main(["build", "--data", str(MINIMAL)])

    dataset = load_dataset(str(MINIMAL))
    assert rc == 0
    assert (tmp_path / "MATRIX.md").read_bytes() == render_markdown(dataset).encode("utf-8")
    assert (tmp_path / "dist" / "index.html").read_bytes() == render_html(dataset).encode("utf-8")


def test_build_check_checks_markdown_only_and_writes_nothing(tmp_path, capsys):
    markdown_out = tmp_path / "MATRIX.md"
    html_out = tmp_path / "dist" / "index.html"
    args = ["--data", str(MINIMAL), "--out", str(markdown_out), "--html-out", str(html_out)]

    assert main(["build", *args]) == 0
    assert html_out.exists()
    html_out.unlink()
    capsys.readouterr()

    rc = main(["build", "--check", *args])
    captured = capsys.readouterr()

    assert rc == 0
    assert "OK" in captured.out
    assert captured.err == ""
    assert not html_out.exists()


def test_build_with_invalid_data_writes_neither_output(tmp_path, capsys):
    markdown_out = tmp_path / "MATRIX.md"
    html_out = tmp_path / "dist" / "index.html"

    rc = main(
        [
            "build",
            "--data",
            str(FIXTURES / "invalid" / "bad-url"),
            "--out",
            str(markdown_out),
            "--html-out",
            str(html_out),
        ]
    )
    captured = capsys.readouterr()

    assert rc == 1
    assert "source-bad-url" in captured.err
    assert not markdown_out.exists()
    assert not html_out.exists()
