import copy
import re
from pathlib import Path

import pytest

from diagram_kit import build, render, svg, tokens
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


def body_of(html):
    assert "<body>" in html and "</body>" in html
    return html.split("<body>", 1)[1].split("</body>", 1)[0]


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
    assert "orange" not in STYLE_CSS.lower()

    hex_re = re.compile(r"#[0-9A-Fa-f]{3,8}\b")
    for source in (COMPONENTS_PY, SVG_PY):
        assert not hex_re.search(source)
        assert "orange" not in source.lower()

    html = render.render_html(SPEC)
    for style_attr in re.findall(r'style="([^"]*)"', html):
        assert not re.search(r"(color|background|fill|stroke)\s*:", style_attr)
    # Every inline style in the sheet is data-driven geometry only.
    body = body_of(html)
    for style_attr in re.findall(r'style="([^"]*)"', body):
        declarations = [part for part in style_attr.split(";") if part.strip()]
        assert declarations
        for declaration in declarations:
            assert re.match(r"^[a-z-]+:[^;]+$", declaration.strip()), declaration


def test_render_contains_required_sections_and_prototype_a_content():
    html = render.render_html(SPEC)
    body = body_of(html)

    required_in_document = [
        "<!DOCTYPE html>",
        '<html lang="zh-CN">',
        tokens.GOOGLE_FONTS_URL,
        "DM Sans",
        "Noto Sans SC",
        "--color-accent: #5B84A6;",
    ]
    for snippet in required_in_document:
        assert snippet in html, snippet

    required_in_body = [
        "Method 01 / 06",
        "覆盖第一",
        "AI 实践矩阵 · 单方法图解",
        "verify-inside-loop",
        "让代理在循环里自测并修正",
        'class="stat-num">23<',
        'class="stat-num">31<',
        "类来源全覆盖",
        "一手证据",
        "6 条中覆盖第一",
        "证据构成",
        "一手 23 · 产品 5 · 二手 3",
        "共同问题",
        "生成结果无法确认是否真的可用。",
        "归并方法",
        "让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，再交给人审。",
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
        'class="sec-index">02<',
        "代表原话",
        "Selected Quotes · 5",
        "Agents perform best when they have a clear target to iterate against.",
        "Always give Claude a way to verify its own work, whether tests, a build, or a screenshot diff.",
        "This kind of tight feedback loop (write code → run tests → fix) is something AI excels at as long as the tests exist.",
        "编译通过不是终点——只有自动化测试和视觉检查都通过，任务才算完成。",
        "验证每个产出都要直接检查真实产物：运行功能、读取真实值、检查 diff。",
        "Cursor",
        "Anthropic",
        "Addy Osmani",
        "Meta Forum",
        "Poteto",
        'class="sec-index">03<',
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
        "数据：ai-practice-matrix · 计数只反映当前已收集样本的覆盖情况，不是全行业统计",
        "generated by diagram_kit",
    ]
    for snippet in required_in_body:
        assert snippet in body, snippet

    assert body.count('class="node flow-node') == 4
    assert body.count('class="step-badge') == 4
    assert body.count('class="quote"') == 4
    assert body.count('class="quote quote--wide"') == 1
    assert body.count('class="limit-list"') == 2
    assert "orange" not in html.lower()
    assert "#D97757" not in html
    assert "#C2613F" not in html


def test_text_is_escaped_in_every_builder():
    spec = copy.deepcopy(SPEC)
    spec["header"]["title_zh"] = '<script>alert("x")</script> & 标题'
    spec["quotes"]["items"][0]["text"] = "<b>quote</b> & stuff"
    spec["limits"]["conditions"]["items"][0] = '<img src=x onerror="alert(1)">'
    html = render.render_html(spec)
    body = body_of(html)
    assert "<script>" not in body
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; 标题" in body
    assert "&lt;b&gt;quote&lt;/b&gt; &amp; stuff" in body
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in body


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


def test_spec_numbers_quotes_and_limits_match_the_dataset():
    dataset = load_dataset(str(DATA_DIR))
    stats_by_id = {stat.method.id: stat for stat in derive_method_stats(dataset)}
    expected = stats_by_id["verify-inside-loop"]

    assert SPEC["slug"] == "verify-inside-loop"
    assert expected.source_count == 23
    assert expected.claim_count == 31
    assert expected.group_count == 4
    assert expected.evidence_counts == {
        "first-party": 23,
        "company-official": 0,
        "product": 5,
        "secondary": 3,
    }

    method = next(m for m in dataset.methods if m.id == "verify-inside-loop")
    assert SPEC["problem_method"]["problem"]["text"] == method.problem
    assert SPEC["problem_method"]["method"]["text"] == method.method

    stat_items = {item["label"]: item for item in SPEC["header"]["stats"]}
    assert stat_items["来源"]["value"] == str(expected.source_count)
    assert stat_items["主张"]["value"] == str(expected.claim_count)
    assert stat_items["类来源全覆盖"]["value"] == str(expected.group_count)
    assert stat_items["一手证据"]["value"] == str(expected.evidence_counts["first-party"])
    assert stat_items["一手证据"]["tag"] == "6 条中覆盖第一"

    # The "覆盖第一" tag is accurate: first-party count is the unique maximum.
    first_party_counts = [
        stat.evidence_counts["first-party"] for stat in derive_method_stats(dataset)
    ]
    assert len(first_party_counts) == len(dataset.methods)
    assert max(first_party_counts) == 23
    assert first_party_counts.count(23) == 1

    segments = SPEC["header"]["mix"]["segments"]
    assert [segment["count"] for segment in segments] == [23, 5, 3]
    assert SPEC["header"]["mix"]["summary"] == "一手 23 · 产品 5 · 二手 3"
    assert expected.evidence_counts["first-party"] + expected.evidence_counts["product"] + expected.evidence_counts["secondary"] == 31

    claims = {claim.id: claim for claim in dataset.claims}
    sources = {source.id: source for source in dataset.sources}
    tier_labels = {
        "first-party": ("一手", "first"),
        "product": ("产品", "product"),
    }
    quotes = SPEC["quotes"]["items"]
    assert len(quotes) == 5
    assert sum(1 for item in quotes if item.get("wide")) == 1
    for item in quotes:
        claim = claims[item["claim_id"]]
        assert claim.method_id == "verify-inside-loop"
        assert item["text"] in claim.quote or (
            claim.translation is not None and item["text"] in claim.translation
        ), item["claim_id"]
        source = sources[claim.source_id]
        assert (item["tier"], item["tier_kind"]) == tier_labels[source.evidence.value]

    assert len(SPEC["limits"]["conditions"]["items"]) == 3
    assert len(SPEC["limits"]["failures"]["items"]) == 4
    assert SPEC["footer"]["right"] == "generated by diagram_kit"


def test_flow_geometry_sits_on_the_8px_grid_and_has_no_overlaps():
    layout = SPEC["flow"]["layout"]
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
        x = max(0, min(a["left"] + a["width"], b["left"] + b["width"]) - max(a["left"], b["left"]))
        y = max(0, min(a["top"] + a["height"], b["top"] + b["height"]) - max(a["top"], b["top"]))
        return x * y

    for index, (name_a, box_a) in enumerate(rects):
        for name_b, box_b in rects[index + 1 :]:
            assert area(box_a, box_b) == 0, (name_a, name_b)


def test_svg_builders_use_classes_not_inline_colors():
    layer = svg.flow_layer(SPEC["flow"]["layout"])
    assert 'class="flow-arrows"' in layer
    assert 'class="diamond-shape"' in layer
    assert 'class="flow-loop"' in layer
    assert "stroke=" not in layer and "fill=" not in layer
    assert "#" not in layer

    for icon in (
        svg.icon_agent(24),
        svg.icon_person(28),
        svg.icon_wrench(24),
        svg.icon_check(16),
        svg.icon_x(16),
        svg.icon_shield(20),
        svg.icon_arrow(),
        svg.icon_arrow_dashed(),
    ):
        assert "stroke=" not in icon and "fill=" not in icon and "#" not in icon
        assert "var(" not in icon

    with pytest.raises(ValueError):
        svg.icon_check(15)


def test_png_sources_registry_and_verify_inside_loop_artifact():
    dataset = load_dataset(str(DATA_DIR))
    method_ids = {method.id for method in dataset.methods}
    assert set(INITIAL_METHOD_IDS) <= method_ids
    # Diagram artifacts cover the initial six methods; methods added later
    # do not have diagrams in the data PRs.
    slugs = ["matrix-overview"] + INITIAL_METHOD_IDS
    from diagram_kit import DIAGRAM_KIT_SPECS

    assert dict(DIAGRAM_KIT_SPECS) == {
        "verify-inside-loop": "diagram_specs.verify_inside_loop"
    }
    assert len(slugs) == 7

    for slug in slugs:
        png = DIAGRAMS_DIR / "{}.png".format(slug)
        excalidraw = DIAGRAMS_DIR / "{}.excalidraw".format(slug)
        assert png.is_file() and png.stat().st_size > 0, slug
        if slug in DIAGRAM_KIT_SPECS:
            assert not excalidraw.exists(), slug
            spec_module = DIAGRAM_KIT_SPECS[slug]
            assert render.load_spec(spec_module)["slug"] == slug
        else:
            assert excalidraw.is_file() and excalidraw.stat().st_size > 0, slug

    verify_png = DIAGRAMS_DIR / "verify-inside-loop.png"
    dimensions = build.png_dimensions(verify_png)
    assert dimensions["width"] == 3200
    assert 3000 <= dimensions["height"] <= 4600
    assert dimensions["height"] % 2 == 0
    assert verify_png.stat().st_size <= 1_500_000

    other_slugs = [slug for slug in slugs if slug != "verify-inside-loop"]
    assert len(other_slugs) == 6
    for slug in other_slugs:
        assert (DIAGRAMS_DIR / "{}.excalidraw".format(slug)).is_file()
