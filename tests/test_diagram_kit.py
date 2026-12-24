import copy
import re
from pathlib import Path

import pytest

from diagram_kit import DIAGRAM_KIT_SPECS, build, components, render, svg, tokens
from diagram_specs.verify_inside_loop import SPEC
from matrix.derive import derive_method_stats
from matrix.loader import load_dataset

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
DIAGRAMS_DIR = REPO_ROOT / "diagrams"
INITIAL_METHOD_IDS = [
    "align-goal-before-building",
    "provide-project-context",
    "verify-inside-loop",
    "human-owns-direction",
    "parallelize-after-boundaries",
    "measure-outcomes-not-usage",
]
STYLE_CSS = (REPO_ROOT / "diagram_kit" / "style.css").read_text(encoding="utf-8")
COMPONENTS_PY = (REPO_ROOT / "diagram_kit" / "components.py").read_text(encoding="utf-8")
SVG_PY = (REPO_ROOT / "diagram_kit" / "svg.py").read_text(encoding="utf-8")
SPEC_FILES = sorted(
    path for path in (REPO_ROOT / "diagram_specs").glob("*.py") if path.name != "__init__.py"
)

EVIDENCE_ORDER = ("first-party", "company-official", "product", "secondary")
EVIDENCE_LABEL = {
    "first-party": "一手",
    "company-official": "官方",
    "product": "产品",
    "secondary": "二手",
}
EVIDENCE_TONE = {
    "first-party": "accent",
    "company-official": "muted",
    "product": "secondary",
    "secondary": "neutral",
}


def all_specs():
    return {
        slug: render.load_spec(module)
        for slug, module in DIAGRAM_KIT_SPECS.items()
    }


def method_specs():
    specs = {
        slug: spec
        for slug, spec in all_specs().items()
        if slug != "matrix-overview"
    }
    assert set(specs) == set(INITIAL_METHOD_IDS)
    return specs


def section_blocks(spec, kind):
    if "sections" in spec:
        return [block for block in spec["sections"] if block.get("kind") == kind]
    return []


def single_block(spec, kind):
    blocks = section_blocks(spec, kind)
    assert len(blocks) == 1, (spec["slug"], kind, len(blocks))
    return blocks[0]


def assert_compact_header(spec):
    expected = {
        "eyebrow": spec["header"]["eyebrow"],
        "top_note": "AI 实践矩阵 · 单方法图解",
        "slug": spec["slug"],
        "title_zh": spec["header"]["title_zh"],
    }
    assert spec["header"] == expected
    assert expected["eyebrow"].startswith("Method ")
    assert expected["eyebrow"].endswith(" / 06")
    assert expected["title_zh"]
    assert "problem_method" not in spec


def assert_no_duplicated_sheet_sections(spec, html):
    body = body_of(html)
    assert 'class="meta-row"' not in body
    assert 'class="stat-num"' not in body
    assert 'class="mix-bar"' not in body
    assert 'class="pm"' not in body
    assert 'class="quote' not in body
    assert 'class="limits-section"' not in body
    assert "selected quotes" not in body.lower()
    assert "limits &amp; signals" not in body.lower()
    for forbidden in (
        "共同问题",
        "归并方法",
        "代表原话",
        "适用边界",
        "适用条件",
        "失效信号",
        "WHEN IT WORKS",
        "FAILURE SIGNALS",
        "类来源全覆盖",
        "一手证据",
        "证据构成",
    ):
        assert forbidden not in body, (spec["slug"], forbidden)


def assert_rendered_contains(html, snippets):
    body = body_of(html)
    for snippet in snippets:
        assert components.esc(snippet) in body, snippet


def body_of(html):
    assert "<body>" in html and "</body>" in html
    return html.split("<body>", 1)[1].split("</body>", 1)[0]


def expected_mix(counts):
    summary_parts = []
    segments = []
    for evidence in EVIDENCE_ORDER:
        count = counts.get(evidence, 0)
        if count:
            summary_parts.append("{} {}".format(EVIDENCE_LABEL[evidence], count))
            segments.append(
                {"tone": EVIDENCE_TONE[evidence], "count": count}
            )
    return " · ".join(summary_parts), segments


def test_palette_is_misty_blue_with_no_warm_cream_or_orange():
    expected = {
        "bg": "#E9F1F7",
        "paper": "#FBFDFF",
        "ink": "#22282D",
        "ink-soft": "#43505B",
        "muted": "#667682",
        "line": "#C4D5E1",
        "line-soft": "#DCE7F0",
        "accent": "#5B84A6",
        "accent-strong": "#3F6A8F",
        "accent-soft": "#D7E7F2",
        "accent-tint": "#F3F8FC",
        "accent-line": "#B8CEDF",
        "mix-secondary": "#8FA9BE",
        "mix-neutral": "#C3D2DD",
    }
    assert dict(tokens.PALETTE) == expected
    for value in tokens.PALETTE.values():
        assert re.match(r"^#[0-9A-F]{6}$", value), value
        red, green, blue = tokens.hex_to_rgb(value)
        # Every neutral leans cool (blue >= red), never warm cream or orange.
        assert blue >= red and green >= red, value
        assert not (red > green + 12 and red > blue + 24), value
    # The page background itself must read as misty blue, not warm cream.
    bg_red, bg_green, bg_blue = tokens.hex_to_rgb(tokens.PALETTE["bg"])
    assert bg_blue > bg_red + 10 and bg_green > bg_red, tokens.PALETTE["bg"]


def test_scales_canvas_and_css_variables_match_the_design_system():
    assert tokens.SPACING == (4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 80)
    assert sorted(tokens.RADIUS_VALUES) == [8, 12, 16, 20, 999]
    assert sorted(tokens.STROKE_VALUES) == [1, 1.5, 2]
    assert tokens.ICON_SIZES == (16, 20, 24, 28)
    assert tokens.CANVAS == {"width": 1600, "pad_y": 64, "pad_x": 80}
    assert tokens.CONTENT_WIDTH == 1440
    assert tokens.LANE_COUNT == 3
    assert tokens.LANE_GAP == 72
    assert tokens.LANE_WIDTH == 432
    assert tokens.FONT_SIZES == (11, 12, 13, 14, 15, 16, 18, 20, 24, 28, 32, 48)
    assert tokens.FONT_STACK == [
        "DM Sans",
        "Noto Sans SC",
        "Noto Sans CJK SC",
        "Helvetica Neue",
        "Helvetica",
        "Arial",
        "sans-serif",
    ]
    for name, value in tokens.PALETTE.items():
        assert "--color-{}: {};".format(name, value) in tokens.css_variables()
    for step in tokens.SPACING:
        assert "--space-{}: {}px;".format(step, step) in tokens.css_variables()
    for size in tokens.FONT_SIZES:
        assert "--text-{}: {}px;".format(size, size) in tokens.css_variables()
    for name, value in tokens.RADII.items():
        assert "--radius-{}: {}px;".format(name, value) in tokens.css_variables()
    for name, value in tokens.STROKES.items():
        assert "--stroke-{}: {}px;".format(name, value) in tokens.css_variables()
    for size in tokens.ICON_SIZES:
        assert "--icon-{}: {}px;".format(size, size) in tokens.css_variables()
    css = tokens.css_variables()
    assert "--canvas-width: 1600px;" in css
    assert "--canvas-pad-y: 64px;" in css
    assert "--canvas-pad-x: 80px;" in css
    assert "--content-width: 1440px;" in css
    assert "--lane-count: 3;" in css
    assert "--lane-width: 432px;" in css
    assert "--lane-gap: 72px;" in css
    assert tokens.css_variables() == css


def test_style_and_builders_have_no_raw_hex_or_spacing_or_inline_colors():
    # style.css references only tokens; the generated :root block is the only
    # place raw hex values appear.
    assert "#" not in STYLE_CSS
    assert not re.search(r"\brgba?\(", STYLE_CSS)
    assert not re.search(r"\bhsla?\(", STYLE_CSS)
    assert not re.search(r"\d+px", STYLE_CSS)
    assert "var(--color-" in STYLE_CSS
    assert "var(--space-" in STYLE_CSS
    assert "var(--stroke-" in STYLE_CSS
    assert "var(--radius-" in STYLE_CSS
    assert "var(--lane-" in STYLE_CSS
    assert "orange" not in STYLE_CSS.lower()
    for selector in (
        ".pipeline",
        ".card-grid",
        ".compare",
        ".lanes",
        ".timeline",
        ".panel",
        ".callout",
        ".node-card",
        ".qnote",
    ):
        assert selector in STYLE_CSS, selector

    hex_re = re.compile(r"#[0-9A-Fa-f]{6}\b")
    for source in (COMPONENTS_PY, SVG_PY):
        assert not hex_re.search(source)
        assert "orange" not in source.lower()
    for path in SPEC_FILES:
        spec_source = path.read_text(encoding="utf-8")
        assert not hex_re.search(spec_source), path.name
        assert not re.search(r"\brgba?\(", spec_source), path.name
        assert "orange" not in spec_source.lower(), path.name

    html = render.render_html(SPEC)
    for style_attr in re.findall(r'style="([^"]*)"', html):
        assert not re.search(r"(color|background|fill|stroke)\s*:", style_attr)
    # Every inline style in every sheet is data-driven geometry only.
    for slug, spec in all_specs().items():
        sheet_html = render.render_html(spec)
        assert "orange" not in sheet_html.lower(), slug
        body = body_of(sheet_html)
        for style_attr in re.findall(r'style="([^"]*)"', body):
            declarations = [part for part in style_attr.split(";") if part.strip()]
            assert declarations, (slug, style_attr)
            for declaration in declarations:
                assert re.match(r"^[a-z-]+:[^;]+$", declaration.strip()), (
                    slug,
                    declaration,
                )


def test_render_contains_required_sections_and_compact_verify_content():
    html = render.render_html(SPEC)
    body = body_of(html)

    required_in_document = [
        "<!DOCTYPE html>",
        '<html lang="zh-CN">',
        tokens.GOOGLE_FONTS_URL,
        "DM Sans",
        "Noto Sans SC",
        "--color-accent: #5B84A6;",
        "--color-bg: #E9F1F7;",
    ]
    for snippet in required_in_document:
        assert snippet in html, snippet

    required_in_body = [
        "Method 01 / 06",
        "AI 实践矩阵 · 单方法图解",
        "verify-inside-loop",
        "让代理在循环里自测并修正",
        'class="sec-index">01<',
        "验证闭环",
        "The Verify Loop",
        "Agent 写代码",
        "运行验证",
        "RUN &amp; CHECK",
        "测试",
        "构建",
        "浏览器截图",
        "通过？",
        "是",
        "否",
        "回到运行验证",
        "人审阅或合并",
        "人做最终验收",
        "自己修复",
        "独立检查",
        "完成与否由独立检查决定，不采信模型自报。",
        "人 / 审阅",
        "主流程",
        "失败回环",
        "判定",
        "数据：ai-practice-matrix · 计数只反映当前已收集样本的覆盖情况，不是全行业统计",
        "generated by diagram_kit",
    ]
    for snippet in required_in_body:
        assert snippet in body, snippet

    # Duplicated mind-map siblings are gone: no stats/mix, problem/method,
    # quotes, limits or coverage tag in the image.
    for forbidden in (
        "覆盖第一",
        "6 条中覆盖第一",
        "类来源全覆盖",
        "一手证据",
        "证据构成",
        "一手 23 · 产品 5 · 二手 3",
        "共同问题",
        "生成结果无法确认是否真的可用。",
        "归并方法",
        "让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，再交给人审。",
        "代表原话",
        "Selected Quotes · 5",
        "Always give Claude a way to verify its own work, whether tests, a build, or a screenshot diff.",
        "This kind of tight feedback loop (write code → run tests → fix) is something AI excels at as long as the tests exist.",
        "编译通过不是终点——只有自动化测试和视觉检查都通过，任务才算完成。",
        "验证每个产出都要直接检查真实产物：运行功能、读取真实值、检查 diff。",
        "Cursor",
        "Anthropic",
        "Addy Osmani",
        "Meta Forum",
        "Poteto",
        "适用边界",
        "Limits &amp; Signals",
        "适用条件",
        "WHEN IT WORKS",
        "失效信号",
        "FAILURE SIGNALS",
        "测试和构建能用一条命令在本地跑",
        "成功标准可写成测试、断言或截图对比",
        "界面任务有浏览器或截图工具",
        "没有测试时 Agent 直接说“都很好”",
        "禁用或删除测试是作弊信号",
        "检查链太慢会拖垮循环",
        "测试本身不可信时只是假信心",
    ):
        assert forbidden not in body, forbidden

    assert body.count('class="node flow-node') == 4
    assert body.count('class="step-badge') == 4
    assert body.count('class="meta-row"') == 0
    assert body.count('class="quote') == 0
    assert body.count('class="limit-list"') == 0
    assert "orange" not in html.lower()
    assert "#D97757" not in html
    assert "#C2613F" not in html


def test_text_is_escaped_in_every_builder():
    spec = copy.deepcopy(SPEC)
    spec["header"]["title_zh"] = '<script>alert("x")</script> & 标题'
    flow = single_block(spec, "flow")
    flow["nodes"][0]["title"] = "<b>node</b> & stuff"
    flow["note"]["title"] = "<i>note</i>"
    flow["note"]["text"] = '<img src=x onerror="alert(1)">'
    html = render.render_html(spec)
    body = body_of(html)
    assert "<script>" not in body
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; 标题" in body
    assert "&lt;b&gt;node&lt;/b&gt; &amp; stuff" in body
    assert "&lt;i&gt;note&lt;/i&gt;" in body
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in body

    overview = copy.deepcopy(render.load_spec("diagram_specs.matrix_overview"))
    overview["sections"][0]["cards"][0]["title"] = "<script>x</script>"
    overview["sections"][0]["cards"][0]["chips"][0] = "<b>chip</b>"
    overview["sections"][2]["items"][0]["text"] = "<img src=x onerror=1>"
    overview_html = render.render_html(overview)
    overview_body = body_of(overview_html)
    assert "<script>" not in overview_body
    assert "&lt;script&gt;x&lt;/script&gt;" in overview_body
    assert "&lt;b&gt;chip&lt;/b&gt;" in overview_body
    assert "&lt;img src=x onerror=1&gt;" in overview_body

    align = copy.deepcopy(
        render.load_spec("diagram_specs.align_goal_before_building")
    )
    graph = single_block(align, "graph")
    card = next(node for node in graph["nodes"] if node["kind"] != "decision")
    card["title"] = "<i>node</i>"
    graph["note"]["title"] = "<b>note</b>"
    graph["note"]["text"] = "<em>detail</em>"
    align_body = body_of(render.render_html(align))
    for raw in ("<i>node</i>", "<b>note</b>", "<em>detail</em>"):
        assert raw not in align_body
    assert "&lt;i&gt;node&lt;/i&gt;" in align_body
    assert "&lt;b&gt;note&lt;/b&gt;" in align_body
    assert "&lt;em&gt;detail&lt;/em&gt;" in align_body

    human = copy.deepcopy(
        render.load_spec("diagram_specs.human_owns_direction")
    )
    lanes = single_block(human, "swimlanes")
    lanes["lanes"][0]["title"] = "<script>lane</script>"
    lanes["lanes"][0]["items"][0] = "<b>item</b>"
    lanes["return_label"] = "<i>return</i>"
    timeline = single_block(human, "timeline")
    timeline["steps"][0]["text"] = "<em>step</em>"
    human_body = body_of(render.render_html(human))
    for raw in ("<script>lane</script>", "<b>item</b>", "<i>return</i>", "<em>step</em>"):
        assert raw not in human_body
    assert "&lt;script&gt;lane&lt;/script&gt;" in human_body
    assert "&lt;b&gt;item&lt;/b&gt;" in human_body
    assert "&lt;i&gt;return&lt;/i&gt;" in human_body
    assert "&lt;em&gt;step&lt;/em&gt;" in human_body

    measure = copy.deepcopy(
        render.load_spec("diagram_specs.measure_outcomes_not_usage")
    )
    compare = single_block(measure, "compare")
    compare["columns"][0]["title"] = "<b>usage</b>"
    compare["columns"][0]["items"][0] = "<script>item</script>"
    measure_body = body_of(render.render_html(measure))
    for raw in ("<b>usage</b>", "<script>item</script>"):
        assert raw not in measure_body
    assert "&lt;b&gt;usage&lt;/b&gt;" in measure_body
    assert "&lt;script&gt;item&lt;/script&gt;" in measure_body

    context = copy.deepcopy(
        render.load_spec("diagram_specs.provide_project_context")
    )
    pipeline = single_block(context, "pipeline")
    pipeline["nodes"][0]["rows"][0] = "<script>row</script>"
    pipeline["note"]["title"] = "<b>note</b>"
    pipeline["note"]["text"] = "<i>desc</i>"
    context_body = body_of(render.render_html(context))
    for raw in ("<script>row</script>", "<b>note</b>", "<i>desc</i>"):
        assert raw not in context_body
    assert "&lt;script&gt;row&lt;/script&gt;" in context_body
    assert "&lt;b&gt;note&lt;/b&gt;" in context_body
    assert "&lt;i&gt;desc&lt;/i&gt;" in context_body


def test_spec_loading_and_render_are_deterministic(tmp_path):
    spec_from_module = render.load_spec("diagram_specs.verify_inside_loop")
    spec_from_file = render.load_spec(
        str(REPO_ROOT / "diagram_specs" / "verify_inside_loop.py")
    )
    first = render.render_html(SPEC)
    second = render.render_html(copy.deepcopy(SPEC))
    third = render.render_html(spec_from_module)
    fourth = render.render_html(spec_from_file)
    assert first == second == third == fourth

    result = build.build(
        "diagram_specs.verify_inside_loop",
        html_dir=str(tmp_path / "dist" / "diagrams"),
        png_dir=str(tmp_path / "diagrams"),
        screenshot=False,
    )
    built_html = Path(result["html"])
    assert built_html.name == "verify-inside-loop.html"
    assert built_html.read_text(encoding="utf-8") == first
    assert result["html_bytes"] == len(first.encode("utf-8"))
    assert "png" not in result

    for slug, module in DIAGRAM_KIT_SPECS.items():
        spec = render.load_spec(module)
        assert spec["slug"] == slug
        html = render.render_html(spec)
        spec_path = REPO_ROOT / "diagram_specs" / (module.split(".")[-1] + ".py")
        assert render.render_html(render.load_spec(str(spec_path))) == html
        assert render.render_html(copy.deepcopy(spec)) == html
        built = build.build(
            module,
            html_dir=str(tmp_path / "dist" / slug),
            png_dir=str(tmp_path / "pngs" / slug),
            screenshot=False,
        )
        output = Path(built["html"])
        assert output.name == "{}.html".format(slug)
        assert output.read_text(encoding="utf-8") == html
        assert built["html_bytes"] == len(html.encode("utf-8"))
        assert "png" not in built


def test_overview_matches_derived_stats_and_source_groups():
    dataset = load_dataset(str(DATA_DIR))
    spec = all_specs()["matrix-overview"]
    html = render.render_html(spec)
    body = body_of(html)

    stats = {item["label"]: item["value"] for item in spec["header"]["stats"]}
    assert stats == {
        "方法": str(len(dataset.methods)),
        "来源": str(len(dataset.sources)),
        "主张": str(len(dataset.claims)),
    }
    assert (len(dataset.methods), len(dataset.sources), len(dataset.claims)) == (
        11,
        37,
        255,
    )

    source_counts = {}
    for source in dataset.sources:
        source_counts[source.evidence.value] = (
            source_counts.get(source.evidence.value, 0) + 1
        )
    summary, segments = expected_mix(source_counts)
    assert summary == "一手 28 · 官方 3 · 产品 4 · 二手 2"
    assert spec["header"]["mix"]["summary"] == summary
    assert spec["header"]["mix"]["segments"] == segments
    assert "AI 实践矩阵" in body
    assert "11" in body and "37" in body and "255" in body

    groups = {}
    for source in dataset.sources:
        groups.setdefault(source.group.value, []).append(source)
    assert {key: len(value) for key, value in groups.items()} == {
        "ai-vendor": 10,
        "kol": 15,
        "global-company": 6,
        "china-company": 6,
    }

    grid = section_blocks(spec, "card_grid")[0]
    assert grid["columns"] == 2
    cards = grid["cards"]
    assert len(cards) == 4
    card_by_title = {card["title"]: card for card in cards}
    expected = [
        ("ai-vendor", "AI 厂商", "10 来源", ["OpenAI", "Anthropic", "Cursor"]),
        (
            "kol",
            "KOL / 实践者",
            "15 来源",
            [
                "Poteto",
                "Matt Pocock",
                "Karpathy",
                "吴恩达",
                "Boris Cherny",
                "Simon Willison",
                "Addy Osmani",
                "Kent Beck",
                "Geoffrey Huntley",
                "Thorsten Ball",
                "Mitchell Hashimoto",
                "Garry Tan（gstack）",
            ],
        ),
        ("global-company", "海外大厂", "6 来源", ["Google", "Meta", "Amazon"]),
        (
            "china-company",
            "国内大厂",
            "6 来源",
            ["阿里", "腾讯", "爱奇艺", "字节等"],
        ),
    ]
    assert len(cards) == len(expected)
    for card, (group, title, badge, chips) in zip(cards, expected):
        assert card["badge"] == badge, title
        assert card["chips"] == chips, title
        assert badge == "{} 来源".format(len(groups[group]))
        assert title in card_by_title, title
        assert card["title"] == title
        assert components.esc(title) in body
        for chip in chips:
            assert components.esc(chip) in body
    kol_authors = {source.author for source in groups["kol"]}
    assert len(kol_authors) == 12
    for chip in expected[1][3]:
        name = chip.split("（", 1)[0]
        assert any(name in author for author in kol_authors), chip
    for chip in expected[2][3]:
        assert any(chip in source.org for source in groups["global-company"]), chip
    for source in groups["ai-vendor"]:
        assert source.org in expected[0][3]
    for chip in ("阿里", "腾讯", "爱奇艺"):
        assert any(chip in source.org for source in groups["china-company"]), chip
    assert "快手" not in body
    assert any("字节" in source.org for source in groups["china-company"])

    method_grid = section_blocks(spec, "card_grid")[1]
    assert method_grid["columns"] == 3
    derived = derive_method_stats(dataset)
    expected_order = [stat.method.id for stat in derived]
    assert expected_order == [
        "verify-inside-loop",
        "human-owns-direction",
        "align-goal-before-building",
        "provide-project-context",
        "parallelize-after-boundaries",
        "measure-outcomes-not-usage",
        "cross-model-review",
        "encode-lessons-in-guardrails",
        "context-economy",
        "small-verifiable-increments",
        "sample-multiple-and-select",
    ]
    method_cards = method_grid["cards"]
    assert len(method_cards) == 11
    assert [card["title"] for card in method_cards] == expected_order
    by_id = {stat.method.id: stat for stat in derived}
    methods = {method.id: method for method in dataset.methods}
    for index, card in enumerate(method_cards):
        stat = by_id[card["title"]]
        assert card["badge"] == "{:02d}".format(index + 1)
        assert card["value"] == "{} / {}".format(stat.source_count, stat.claim_count)
        assert card["value_label"] == "来源 / 主张"
        assert card["text"] == methods[card["title"]].method
        if stat.group_count == 4:
            assert card["chips"] == ["4 类来源全覆盖"]
        else:
            assert card["chips"] == ["覆盖 {} 类来源".format(stat.group_count)]
    expected_values = {
        "verify-inside-loop": "29 / 42",
        "human-owns-direction": "27 / 40",
        "align-goal-before-building": "25 / 31",
        "provide-project-context": "25 / 33",
        "parallelize-after-boundaries": "19 / 23",
        "measure-outcomes-not-usage": "18 / 24",
        "encode-lessons-in-guardrails": "15 / 19",
        "context-economy": "13 / 13",
        "cross-model-review": "11 / 14",
        "small-verifiable-increments": "11 / 11",
        "sample-multiple-and-select": "5 / 5",
    }
    assert {card["title"]: card["value"] for card in method_cards} == expected_values

    notes = single_block(spec, "callouts")
    assert notes["columns"] == 2
    assert len(notes["items"]) == 6
    note_text = "\n".join(
        "{} {}".format(item.get("title", ""), item.get("text", ""))
        for item in notes["items"]
    )
    four_group_methods = [
        stat for stat in derived if stat.group_count == 4
    ]
    assert len(four_group_methods) == 7
    assert "共识最强" in note_text and "verify-inside-loop" in note_text
    assert "覆盖最低" in note_text and "sample-multiple-and-select" in note_text
    assert "初始六条中覆盖最低" in note_text
    assert "measure-outcomes-not-usage" in note_text
    assert "谨慎使用" in note_text
    assert "6 条方法都覆盖 4 类来源" in note_text
    assert "全部 11 条中有 7 条覆盖 4 类" in note_text
    assert "计数是样本覆盖不是全行业统计" in note_text
    assert "初始六条方法已有方法图" in note_text
    assert_rendered_contains(
        html,
        [
            "AI 实践矩阵",
            "方法",
            "来源",
            "主张",
            "来源证据构成",
            "一手 28 · 官方 3 · 产品 4 · 二手 2",
            "Garry Tan（gstack）",
            "共识最强",
            "覆盖最低",
            "sample-multiple-and-select",
            "初始六条中覆盖最低",
            "measure-outcomes-not-usage",
            "6 条方法都覆盖 4 类来源",
            "全部 11 条中有 7 条覆盖 4 类",
            "计数是样本覆盖不是全行业统计",
            "初始六条方法已有方法图",
            "generated by diagram_kit",
        ],
    )


def test_method_specs_are_compact_and_drop_duplicated_sheet_sections():
    dataset = load_dataset(str(DATA_DIR))
    methods = {method.id: method for method in dataset.methods}
    specs = method_specs()
    assert set(specs) == set(INITIAL_METHOD_IDS)
    assert set(INITIAL_METHOD_IDS) <= set(methods)
    expected_kinds = {
        "verify-inside-loop": ["flow"],
        "align-goal-before-building": ["graph"],
        "human-owns-direction": ["swimlanes", "timeline"],
        "provide-project-context": ["pipeline"],
        "measure-outcomes-not-usage": ["compare"],
        "parallelize-after-boundaries": ["graph"],
    }
    assert set(expected_kinds) == set(INITIAL_METHOD_IDS)

    for slug, spec in specs.items():
        assert spec["slug"] == slug
        assert spec["footer"]["right"] == "generated by diagram_kit"
        assert "不是全行业统计" in spec["footer"]["left"]
        # MarkBrief renders the sibling mind-map nodes for stats, problem,
        # method, counterexamples, quotes and limits; the image is flow-only.
        assert_compact_header(spec)
        assert [block["kind"] for block in spec["sections"]] == expected_kinds[slug], slug
        html = render.render_html(spec)
        assert_no_duplicated_sheet_sections(spec, html)
        body = body_of(html)
        method = methods[slug]
        assert method.problem not in body, slug
        assert method.method not in body, slug
        assert_rendered_contains(
            html,
            [
                "AI 实践矩阵 · 单方法图解",
                spec["header"]["title_zh"],
                "generated by diagram_kit",
            ],
        )


def test_align_goal_flow_only_compact_sheet():
    spec = all_specs()["align-goal-before-building"]
    html = render.render_html(spec)
    body = body_of(html)

    # Minimal header: eyebrow, top note, slug and Chinese title only.
    assert spec["header"] == {
        "eyebrow": "Method 02 / 06",
        "top_note": "AI 实践矩阵 · 单方法图解",
        "slug": "align-goal-before-building",
        "title_zh": "先对齐目标再动手",
    }
    assert "problem_method" not in spec
    assert [block["kind"] for block in spec["sections"]] == ["graph"]
    assert 'class="meta-row"' not in body
    assert 'class="stat-num"' not in body
    assert 'class="mix-bar"' not in body
    assert 'class="pm"' not in body

    # Duplicated mind-map siblings are gone: no counterexamples panel, quotes,
    # limits or stats/evidence text in the image.
    lowered = body.lower()
    for forbidden in (
        "counterexamples",
        "selected quotes",
        "limits & signals",
        "when it works",
        "failure signals",
    ):
        assert forbidden not in lowered, forbidden
    for forbidden in (
        "共同问题",
        "归并方法",
        "反例与边界",
        "代表原话",
        "适用边界",
        "适用条件",
        "失效信号",
        "Boris Cherny",
        "Poteto",
        "intent.md",
        "spec.md",
        "plan.md",
    ):
        assert forbidden not in body, forbidden

    graph = single_block(spec, "graph")
    assert graph["section"] == {
        "index": "01",
        "kicker": "先对齐再动手",
        "en": "THE ALIGNMENT FLOW",
    }
    labels = " ".join(node.get("label", "") for node in graph["nodes"])
    titles = " ".join(node.get("title", "") for node in graph["nodes"])
    assert "改动大吗" in labels
    for title in ("意图与问题", "规格与验收条件", "计划", "执行", "直接做"):
        assert title in titles, title
    label_text = " ".join(label["text"] for label in graph["layout"]["labels"])
    assert "小改动" in label_text
    assert "大任务" in label_text
    assert "不符合预期" in label_text and "回到计划重做" in label_text
    assert any(
        edge.get("from") == "execute"
        and edge.get("to") == "plan"
        and edge.get("route") == "below"
        and edge.get("style") == "loop"
        and edge.get("dashed")
        for edge in graph["layout"]["edges"]
    ), "align-goal needs a dashed rework loop from execute back to plan"
    assert len(graph["nodes"]) == 6
    assert sum(1 for node in graph["nodes"] if node["kind"] == "decision") == 1
    assert graph["note"]["title"] == "计划是契约"
    assert [item["label"] for item in graph["legend"]] == [
        "步骤",
        "判定",
        "不符合预期回环",
    ]
    assert body.count('class="node flow-node') == 5
    assert body.count('class="step-badge') == 4

    assert_rendered_contains(
        html,
        [
            "Method 02 / 06",
            "AI 实践矩阵 · 单方法图解",
            "align-goal-before-building",
            "先对齐目标再动手",
            "先对齐再动手",
            "THE ALIGNMENT FLOW",
            "意图与问题",
            "规格与验收条件",
            "直接做",
            "计划 / 分阶段",
            "执行",
            "改动大吗？",
            "小改动",
            "大任务",
            "不符合预期 → 回到计划重做",
            "计划是契约",
            "先写清意图、规格与验收条件；执行偏离时回到计划重做，而不是就地硬改。",
            "步骤",
            "判定",
            "不符合预期回环",
            "generated by diagram_kit",
        ],
    )


def test_provide_context_compact_pipeline_sheet():
    spec = all_specs()["provide-project-context"]
    html = render.render_html(spec)
    body = body_of(html)
    assert_compact_header(spec)
    assert [block["kind"] for block in spec["sections"]] == ["pipeline"]

    pipeline = single_block(spec, "pipeline")
    nodes = pipeline["nodes"]
    assert [node["kind"] for node in nodes] == ["list", "card", "agent"]
    rows = nodes[0]["rows"]
    assert len(rows) == 5
    joined_rows = " ".join(rows)
    for snippet in (
        "代码库导航与模块索引",
        "CLAUDE.md",
        "AGENTS.md",
        "约定",
        "命令",
        "架构",
        "常见错误",
        "一页以内",
        "示例查询与设计文档",
        "领域知识与历史需求",
        "错误经验 → 规则或工具",
    ):
        assert snippet in joined_rows, snippet
    assert "按需上下文" in nodes[1]["title"]
    assert nodes[2]["title"] == "Agent"
    assert len(pipeline.get("arrows", [])) == 2
    assert pipeline["note"] == {
        "title": "三条原则",
        "text": "简洁 · 按需加载 · 持续维护",
    }

    assert_rendered_contains(
        html,
        [
            "Method 04 / 06",
            "AI 实践矩阵 · 单方法图解",
            "provide-project-context",
            "给够用且可维护的上下文",
            "上下文如何进入",
            "CONTEXT FLOW",
            "项目输入",
            "按需上下文",
            "Agent",
            "整理",
            "读取",
            "三条原则",
            "简洁 · 按需加载 · 持续维护",
            "CLAUDE.md / AGENTS.md",
            "generated by diagram_kit",
        ],
    )
    assert body.count('class="pipeline-node') == 3
    assert body.count('class="info-card') == 0
    assert body.count('class="meta-row"') == 0
    assert body.count('class="quote') == 0
    assert body.count('class="limit-list"') == 0
    for forbidden in (
        "THREE PRINCIPLES",
        "只放每次会话都该知道的内容，控制在一页以内。",
        "规则、技能与上下文按任务需要加载，而不是每次全量读取。",
        "随错误重复出现持续更新，并像代码一样评审。",
        "SELECTED QUOTES · 5",
        "50+ specialized AI agents",
        "59 concise context files",
        "AGENTS.md 中每一行对应一次真实错误行为",
        "Most of the craft of getting good results out of an LLM",
        "Mitchell Hashimoto",
        "Simon Willison",
        "Addy Osmani",
        "LIMITS &amp; SIGNALS",
        "WHEN IT WORKS",
        "FAILURE SIGNALS",
        "适用条件",
        "失效信号",
        "过期或过大的文档挤占上下文",
        "product 证据 8 条只说明产品能力",
        "规则只增不减，每次会话全量读取",
        "上下文与代码不一致",
        "类来源全覆盖",
        "一手证据",
        "证据构成",
        "一手 14 · 官方 3 · 产品 8 · 二手 3",
        "共同问题",
        "Agent 不懂项目的约定和隐性知识。",
        "归并方法",
        "给够用且可维护的上下文：代码导航、关键约定、依赖关系和领域知识按需提供。",
    ):
        assert forbidden not in body, forbidden


def test_human_direction_compact_swimlanes_and_timeline():
    spec = all_specs()["human-owns-direction"]
    html = render.render_html(spec)
    body = body_of(html)
    assert_compact_header(spec)
    assert [block["kind"] for block in spec["sections"]] == ["swimlanes", "timeline"]

    lanes = single_block(spec, "swimlanes")
    assert len(lanes["lanes"]) == 3
    assert [lane["title"] for lane in lanes["lanes"]] == ["人", "Agent", "独立检查"]
    assert lanes["return_label"] == "继续 / 打回 / 上线"
    human_items = " ".join(lanes["lanes"][0]["items"])
    for snippet in ("目标与需求", "优先级", "验收判断", "最终问责"):
        assert snippet in human_items, snippet
    agent_items = " ".join(lanes["lanes"][1]["items"])
    for snippet in ("实现", "自测与迭代", "可检查的 PR", "证据"):
        assert snippet in agent_items, snippet
    check_items = " ".join(lanes["lanes"][2]["items"])
    for snippet in ("测试", "构建", "类型检查", "独立评审", "安全", "自动检查链"):
        assert snippet in check_items, snippet

    timeline = single_block(spec, "timeline")
    steps = timeline["steps"]
    assert len(steps) == 3
    assert [step["phase"] for step in steps] == ["前期", "中间", "后期"]
    assert [step["level"] for step in steps] == [3, 1, 2]
    assert "高注意力" in steps[0]["title"]
    assert "意图" in steps[0]["text"] and "方案" in steps[0]["text"]
    assert "Agent" in steps[1]["title"]
    assert "验收" in steps[2]["text"] or "验收" in steps[2]["title"]

    assert_rendered_contains(
        html,
        [
            "Method 03 / 06",
            "AI 实践矩阵 · 单方法图解",
            "human-owns-direction",
            "人把握方向，Agent 承担执行",
            "三方分工",
            "Who Owns What",
            "人",
            "Agent",
            "独立检查",
            "继续 / 打回 / 上线",
            "目标与需求",
            "最终问责",
            "自动检查链",
            "注意力分配",
            "Attention Timeline",
            "高注意力",
            "尽量交给 Agent",
            "少量注意力",
            "澄清意图与方案",
            "执行、自测与迭代",
            "最终验收",
            "generated by diagram_kit",
        ],
    )
    assert body.count('class="lane ') == 3
    assert body.count('class="tl-step') == 3
    assert body.count('class="meta-row"') == 0
    assert body.count('class="callout') == 0
    assert body.count('class="quote') == 0
    assert body.count('class="limit-list"') == 0
    for forbidden in (
        "边界提示",
        "BOUNDARY NOTE",
        "不是每一步都要人批准，按风险分级。",
        "Anthropic 要求组织先划分风险等级并指定技术负责人",
        "SELECTED QUOTES · 5",
        "Verdict is mine",
        "A human team mate always makes this call",
        "Boris Cherny",
        "快手技术沙龙",
        "Kent Beck",
        "LIMITS &amp; SIGNALS",
        "WHEN IT WORKS",
        "FAILURE SIGNALS",
        "适用条件",
        "失效信号",
        "类来源全覆盖",
        "一手证据",
        "证据构成",
        "一手 18 · 官方 4 · 产品 5 · 二手 3",
        "共同问题",
        "代理能执行，但不掌握用户需求和产品取舍。",
        "归并方法",
        "人把握方向，Agent 承担执行：人补充场景、优先级和验收判断，Agent 完成可检查的工作。",
    ):
        assert forbidden not in body, forbidden


def test_parallelize_compact_decision_graph():
    spec = all_specs()["parallelize-after-boundaries"]
    html = render.render_html(spec)
    body = body_of(html)
    assert_compact_header(spec)
    assert [block["kind"] for block in spec["sections"]] == ["graph"]

    graph = single_block(spec, "graph")
    decisions = [node for node in graph["nodes"] if node["kind"] == "decision"]
    assert len(decisions) == 1
    question = decisions[0]["label"]
    for snippet in ("任务能拆成独立边界", "不同文件/模块", "结果可验"):
        assert snippet in question, snippet
    titles = " ".join(node.get("title", "") for node in graph["nodes"])
    subtitles = " ".join(node.get("subtitle", "") for node in graph["nodes"])
    for snippet in ("先单 Agent 做深", "多个 Agent 并行", "各自检查", "汇总评审"):
        assert snippet in titles, snippet
    assert "worktree" in subtitles or "worktree" in titles
    label_text = " ".join(label["text"] for label in graph["layout"]["labels"])
    assert "是" in label_text and "否" in label_text
    assert len(graph["layout"]["edges"]) >= 4
    assert graph["note"] == {
        "title": "拆解先行",
        "text": "先按文件/模块边界拆出独立任务，再决定是否并行。",
    }
    assert [item["label"] for item in graph["legend"]] == [
        "判定",
        "执行步骤",
        "流程",
    ]

    assert_rendered_contains(
        html,
        [
            "Method 06 / 06",
            "AI 实践矩阵 · 单方法图解",
            "parallelize-after-boundaries",
            "可拆可验后再并行",
            "决策流程",
            "WHEN TO PARALLELIZE",
            "任务能拆成独立边界",
            "不同文件/模块",
            "结果可验？",
            "是",
            "否",
            "先单 Agent 做深",
            "做深一个，再做下一个",
            "多个 Agent 并行",
            "各自独立 worktree",
            "各自检查",
            "独立验证自己的产出",
            "汇总评审",
            "人审阅所有结果",
            "拆解先行",
            "先按文件/模块边界拆出独立任务，再决定是否并行。",
            "判定",
            "执行步骤",
            "流程",
            "generated by diagram_kit",
        ],
    )
    assert body.count('class="node flow-node') == 4
    assert body.count('class="step-badge') == 3
    assert body.count('class="meta-row"') == 0
    assert body.count('class="panel') == 0
    assert body.count('class="quote') == 0
    assert body.count('class="limit-list"') == 0
    for forbidden in (
        "覆盖最低",
        "6 条中覆盖最低",
        "谨慎使用",
        "串行车道",
        "SERIAL LANE",
        "共享文件、共享构建与测试",
        "串行，只给 1 个",
        "Huntley",
        "500 个并行子代理",
        "You may use up to 500 parrallel subagents",
        "SELECTED QUOTES · 5",
        "Boris Cherny",
        "Addy Osmani",
        "Mitchell Hashimoto",
        "Poteto",
        "当你把一个问题做深",
        "LIMITS &amp; SIGNALS",
        "WHEN IT WORKS",
        "FAILURE SIGNALS",
        "适用条件",
        "失效信号",
        "类来源全覆盖",
        "一手证据",
        "证据构成",
        "一手 12 · 产品 3 · 二手 2",
        "共同问题",
        "单个 Agent 处理复杂任务慢，或越做越乱。",
        "归并方法",
        "在任务可拆、结果可验后再并行：按角色或模块分工，用独立检查提高吞吐。",
    ):
        assert forbidden not in body, forbidden


def test_measure_outcomes_compact_compare_sheet():
    spec = all_specs()["measure-outcomes-not-usage"]
    html = render.render_html(spec)
    body = body_of(html)
    assert_compact_header(spec)
    assert [block["kind"] for block in spec["sections"]] == ["compare"]

    compare = single_block(spec, "compare")
    assert len(compare["columns"]) == 2
    left, right = compare["columns"]
    assert "别把过程用量当结果" in left["title"]
    assert left["tone"] == "muted"
    assert left["items"] == [
        "token 消耗",
        "代码行数",
        "生成次数",
        "调用量",
        "只看编码耗时",
    ]
    assert "看交付结果" in right["title"]
    assert right["tone"] == "accent"
    assert right["items"] == [
        "能运行的系统",
        "通过测试与评审的改动",
        "更少缺陷或事故",
        "端到端交付周期",
        "业务影响",
    ]

    assert_rendered_contains(
        html,
        [
            "Method 05 / 06",
            "AI 实践矩阵 · 单方法图解",
            "measure-outcomes-not-usage",
            "看交付结果，不追使用量",
            "过程用量 vs 交付结果",
            "USAGE vs OUTCOMES",
            "别把过程用量当结果",
            "USAGE IS NOT OUTCOME",
            "token 消耗",
            "代码行数",
            "生成次数",
            "调用量",
            "只看编码耗时",
            "看交付结果",
            "DELIVERED OUTCOMES",
            "能运行的系统",
            "通过测试与评审的改动",
            "更少缺陷或事故",
            "端到端交付周期",
            "业务影响",
            "generated by diagram_kit",
        ],
    )
    assert body.count('class="compare-col') == 2
    assert body.count('class="meta-row"') == 0
    assert body.count('class="callout') == 0
    assert body.count('class="panel') == 0
    assert body.count('class="quote') == 0
    assert body.count('class="limits-section"') == 0
    for forbidden in (
        "陷阱",
        "THE TRAP",
        "把公司自报的使用量当成结果",
        "SELF-REPORTED USAGE",
        "95%",
        "40%",
        "腾讯",
        "CodeBuddy",
        "公司自报",
        "未经独立验证",
        "怎么量",
        "HOW TO MEASURE",
        "PR 历史与事故跟踪",
        "盲评",
        "被标记代码",
        "Outdated Rate",
        "编码耗时明显下降，但端到端交付周期却没有同比改善",
        "SELECTED QUOTES · 5",
        "throughput without quality",
        "CodeBuddy has helped reshape",
        "Meta",
        "Amazon",
        "Poteto",
        "LIMITS &amp; SIGNALS",
        "WHEN IT WORKS",
        "FAILURE SIGNALS",
        "适用条件",
        "失效信号",
        "能定义可观察的交付结果与质量门槛",
        "没有基线与独立验证",
        "类来源全覆盖",
        "一手证据",
        "证据构成",
        "一手 12 · 官方 3 · 二手 4",
        "共同问题",
        "团队把使用量误当成实际收益。",
        "归并方法",
        "看交付结果，不追使用量本身：结合质量、交付和业务影响判断是否有效。",
    ):
        assert forbidden not in body, forbidden


def test_verify_flow_geometry_sits_on_the_8px_grid_and_has_no_overlaps():
    layout = single_block(SPEC, "flow")["layout"]
    assert layout["width"] == tokens.CONTENT_WIDTH == 1440
    assert layout["height"] % 8 == 0
    assert layout["main_y"] % 8 == 0
    assert layout["loop_x"] % 8 == 0

    rects = []
    for slot, box in layout["nodes"].items():
        for key in ("left", "top", "width", "height"):
            assert box[key] % 8 == 0, (slot, key, box[key])
        assert box["left"] >= 0 and box["top"] >= 0
        assert box["left"] + box["width"] <= layout["width"]
        assert box["top"] + box["height"] <= layout["height"]
        rects.append((slot, box))

    diamond = layout["diamond"]
    for key in ("cx", "cy", "radius"):
        assert diamond[key] % 8 == 0, (key, diamond[key])
    diamond_box = {
        "left": diamond["cx"] - diamond["radius"],
        "top": diamond["cy"] - diamond["radius"],
        "width": diamond["radius"] * 2,
        "height": diamond["radius"] * 2,
    }
    assert diamond_box["left"] >= 0
    assert diamond_box["left"] + diamond_box["width"] <= layout["width"]
    assert diamond_box["top"] >= 0
    assert diamond_box["top"] + diamond_box["height"] <= layout["height"]
    rects.append(("diamond", diamond_box))

    for label_slot, pos in layout["labels"].items():
        for key in ("left", "top"):
            assert pos[key] % 8 == 0, (label_slot, key, pos[key])
        assert 0 <= pos["left"] <= layout["width"]
        assert 0 <= pos["top"] <= layout["height"]

    def area(a, b):
        x = max(
            0,
            min(a["left"] + a["width"], b["left"] + b["width"])
            - max(a["left"], b["left"]),
        )
        y = max(
            0,
            min(a["top"] + a["height"], b["top"] + b["height"])
            - max(a["top"], b["top"]),
        )
        return x * y

    for index, (name_a, box_a) in enumerate(rects):
        for name_b, box_b in rects[index + 1 :]:
            assert area(box_a, box_b) == 0, (name_a, name_b)


def test_graph_geometry_sits_on_the_8px_grid_and_has_no_overlaps():
    def area(a, b):
        x = max(
            0,
            min(a["left"] + a["width"], b["left"] + b["width"])
            - max(a["left"], b["left"]),
        )
        y = max(
            0,
            min(a["top"] + a["height"], b["top"] + b["height"])
            - max(a["top"], b["top"]),
        )
        return x * y

    checked = 0
    for slug, spec in all_specs().items():
        render.validate_spec(spec)
        for block in section_blocks(spec, "graph"):
            checked += 1
            layout = block["layout"]
            assert layout["width"] == tokens.CONTENT_WIDTH == 1440, slug
            assert layout["height"] % 8 == 0, slug
            assert layout.get("arrow_head", 8) == 8, slug
            rects = []
            for slot, box in layout["nodes"].items():
                for key in ("left", "top", "width", "height"):
                    assert box[key] % 8 == 0, (slug, slot, key, box[key])
                assert box["width"] > 0 and box["height"] > 0, (slug, slot)
                assert box["left"] >= 0 and box["top"] >= 0, (slug, slot)
                assert box["left"] + box["width"] <= layout["width"], (slug, slot)
                assert box["top"] + box["height"] <= layout["height"], (slug, slot)
                rects.append((slot, box))
            for slot, diamond in layout.get("diamonds", {}).items():
                for key in ("cx", "cy", "radius"):
                    assert diamond[key] % 8 == 0, (slug, slot, key)
                assert diamond["radius"] > 0
                box = {
                    "left": diamond["cx"] - diamond["radius"],
                    "top": diamond["cy"] - diamond["radius"],
                    "width": diamond["radius"] * 2,
                    "height": diamond["radius"] * 2,
                }
                assert box["left"] >= 0 and box["top"] >= 0, (slug, slot)
                assert box["left"] + box["width"] <= layout["width"], (slug, slot)
                assert box["top"] + box["height"] <= layout["height"], (slug, slot)
                rects.append((slot, box))
            for label in layout.get("labels", []):
                for key in ("left", "top"):
                    assert label[key] % 8 == 0, (slug, label.get("text"), key)
                assert 0 <= label["left"] <= layout["width"]
                assert 0 <= label["top"] <= layout["height"]
            for edge in layout.get("edges", []):
                for side in ("from", "to"):
                    assert edge[side] in layout["nodes"] or edge[side] in layout.get(
                        "diamonds", {}
                    ), (slug, edge)
                if "offset" in edge:
                    assert edge["offset"] % 8 == 0, (slug, edge)
                assert edge.get("style", "main") in ("main", "loop")
            for index, (name_a, box_a) in enumerate(rects):
                for name_b, box_b in rects[index + 1 :]:
                    assert area(box_a, box_b) == 0, (slug, name_a, name_b)
            for node in block["nodes"]:
                if node["kind"] == "decision" or not node.get("step"):
                    continue
                box = layout["nodes"][node["slot"]]
                assert box["top"] >= 16, (slug, node["slot"])
                if node["kind"] == "run":
                    assert box["left"] + box["width"] <= layout["width"] - 16, (
                        slug,
                        node["slot"],
                    )
                else:
                    assert box["left"] >= 16, (slug, node["slot"])
    assert checked >= 2


def test_kit_layout_primitives_and_validation_guards():
    for name in svg.icon_names():
        icon = svg.icon(name, 24)
        assert 'data-icon="{}"'.format(name) in icon
        assert "stroke=" not in icon and "fill=" not in icon and "#" not in icon
        assert "var(" not in icon
    with pytest.raises(ValueError):
        svg.icon("not-an-icon", 24)
    with pytest.raises(ValueError):
        svg.icon_check(15)
    for name in (
        "icon_agent",
        "icon_person",
        "icon_wrench",
        "icon_check",
        "icon_x",
        "icon_shield",
        "icon_arrow",
        "icon_arrow_dashed",
    ):
        assert callable(getattr(svg, name))

    layer = svg.flow_layer(single_block(SPEC, "flow")["layout"])
    assert 'class="flow-arrows"' in layer
    assert 'class="diamond-shape"' in layer
    assert 'class="flow-loop"' in layer
    assert "stroke=" not in layer and "fill=" not in layer
    assert "#" not in layer

    graph_layout = {
        "width": 1440,
        "height": 400,
        "nodes": {
            "a": {"left": 16, "top": 16, "width": 240, "height": 128},
            "b": {"left": 352, "top": 16, "width": 240, "height": 128},
            "c": {"left": 880, "top": 16, "width": 240, "height": 128},
        },
        "diamonds": {"ask": {"cx": 704, "cy": 80, "radius": 72}},
        "edges": [
            {"from": "a", "to": "b"},
            {"from": "b", "to": "ask"},
            {"from": "ask", "to": "c"},
            {"from": "c", "to": "b", "route": "below", "offset": 64,
             "style": "loop", "dashed": True},
        ],
        "labels": [{"text": "是", "left": 752, "top": 48}],
    }
    graph_layer = svg.graph_layer(graph_layout)
    assert 'class="flow-arrows"' in graph_layer
    assert 'class="flow-main"' in graph_layer
    assert 'class="flow-loop"' in graph_layer
    assert 'class="flow-loop-line"' in graph_layer
    assert graph_layer.count('class="diamond-shape"') == 1
    assert "stroke=" not in graph_layer and "fill=" not in graph_layer
    assert "#" not in graph_layer
    assert "var(" not in graph_layer

    return_layer = svg.lane_return_layer()
    assert 'class="lane-return-arrows"' in return_layer
    assert 'class="flow-loop-line"' in return_layer
    assert 'viewBox="0 0 1440 64"' in return_layer
    assert "stroke=" not in return_layer and "fill=" not in return_layer

    bad_overview = copy.deepcopy(render.load_spec("diagram_specs.matrix_overview"))
    bad_overview["sections"].append({"kind": "nope"})
    with pytest.raises(ValueError):
        render.validate_spec(bad_overview)

    bad_compare = copy.deepcopy(
        render.load_spec("diagram_specs.measure_outcomes_not_usage")
    )
    single_block(bad_compare, "compare")["columns"].pop()
    with pytest.raises(ValueError):
        render.validate_spec(bad_compare)

    bad_lanes = copy.deepcopy(
        render.load_spec("diagram_specs.human_owns_direction")
    )
    single_block(bad_lanes, "swimlanes")["lanes"].pop()
    with pytest.raises(ValueError):
        render.validate_spec(bad_lanes)

    bad_width = copy.deepcopy(
        render.load_spec("diagram_specs.align_goal_before_building")
    )
    single_block(bad_width, "graph")["layout"]["width"] = 1400
    with pytest.raises(ValueError):
        render.validate_spec(bad_width)

    with pytest.raises(ValueError):
        components.render_block({"kind": "nope"})


def test_png_sources_registry_and_all_diagram_artifacts():
    dataset = load_dataset(str(DATA_DIR))
    method_ids = {method.id for method in dataset.methods}
    assert set(INITIAL_METHOD_IDS) <= method_ids
    slugs = ["matrix-overview"] + INITIAL_METHOD_IDS
    assert len(slugs) == 7
    assert list(DIAGRAM_KIT_SPECS) == [
        "matrix-overview",
        "verify-inside-loop",
        "align-goal-before-building",
        "human-owns-direction",
        "provide-project-context",
        "measure-outcomes-not-usage",
        "parallelize-after-boundaries",
    ]
    assert set(DIAGRAM_KIT_SPECS) == set(slugs)
    assert dict(DIAGRAM_KIT_SPECS) == {
        slug: "diagram_specs.{}".format(slug.replace("-", "_"))
        for slug in slugs
    }

    for slug in slugs:
        png = DIAGRAMS_DIR / "{}.png".format(slug)
        excalidraw = DIAGRAMS_DIR / "{}.excalidraw".format(slug)
        assert png.is_file() and png.stat().st_size > 0, slug
        assert not excalidraw.exists(), slug
        spec_module = DIAGRAM_KIT_SPECS[slug]
        assert render.load_spec(spec_module)["slug"] == slug
        dimensions = build.png_dimensions(png)
        assert dimensions["width"] == 3200, slug
        if slug == "matrix-overview":
            assert 2000 <= dimensions["height"] <= 8000, (slug, dimensions)
        else:
            # Compact method sheets carry only their diagram, not the full
            # stats/problem/quotes/limits page.
            assert 1200 <= dimensions["height"] <= 3200, (slug, dimensions)
        assert dimensions["height"] % 2 == 0, slug
        assert png.stat().st_size <= 1_500_000, (slug, png.stat().st_size)

    verify_png = DIAGRAMS_DIR / "verify-inside-loop.png"
    assert 1800 <= build.png_dimensions(verify_png)["height"] <= 2400
    assert list(DIAGRAMS_DIR.glob("*.excalidraw")) == []
