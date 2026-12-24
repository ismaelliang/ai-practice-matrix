"""HTML builders for diagram sheets. Every text value is escaped."""

import html

from . import svg

FULLWIDTH_SPACE = "\u3000"


def esc(value):
    return html.escape(str(value), quote=True)


def _px(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return "{}px".format(value)


def _box_style(box):
    return "left:{};top:{};width:{};height:{};".format(
        _px(box["left"]),
        _px(box["top"]),
        _px(box["width"]),
        _px(box["height"]),
    )


def _pos_style(pos):
    return "left:{};top:{};".format(_px(pos["left"]), _px(pos["top"]))


def sheet(content):
    return '<main class="sheet">\n{}\n</main>'.format(content)


def rule():
    return '<hr class="rule" />'


# ---------------------------------------------------------------------------
# Header


def _stat(stat):
    tag = ""
    if stat.get("tag"):
        tag = '<span class="stat-tag">{}</span>'.format(esc(stat["tag"]))
    return (
        '<div class="stat">'
        '<div class="stat-num">{}</div>'
        '<div class="stat-label">{}{}</div>'
        "</div>"
    ).format(esc(stat["value"]), esc(stat["label"]), tag)


MIX_TONES = ("accent", "secondary", "neutral", "muted")


def _mix(mix):
    segments = mix["segments"]
    total = sum(segment["count"] for segment in segments)
    bars = []
    for segment in segments:
        tone = segment["tone"]
        if tone not in MIX_TONES:
            raise ValueError("unknown mix segment tone: {!r}".format(tone))
        grow = 0 if total == 0 else float(segment["count"]) / total
        # flex-grow carries the data-driven share; CSS owns the colours.
        bars.append(
            '<i class="mix-seg mix-seg--{}" style="flex-grow:{:.6f}"></i>'.format(
                tone, grow
            )
        )
    if not bars:
        bars = ['<i class="mix-seg mix-seg--neutral" style="flex-grow:1"></i>']
    return (
        '<div class="mix">'
        '<div class="mix-head">'
        '<span class="mix-label">{label}</span>'
        '<span class="mix-value">{summary}</span>'
        "</div>"
        '<div class="mix-bar">{bars}</div>'
        "</div>"
    ).format(
        label=esc(mix["label"]),
        summary=esc(mix["summary"]),
        bars="".join(bars),
    )


def header(header_spec):
    eyebrow_bits = [header_spec["eyebrow"]]
    if header_spec.get("eyebrow_note"):
        eyebrow_bits.append(header_spec["eyebrow_note"])
    eyebrow_text = " · ".join(eyebrow_bits)
    stats = "".join(_stat(stat) for stat in header_spec.get("stats", []))
    if header_spec.get("title_zh"):
        title_html = (
            '<h1 class="title">'
            '<span class="slug">{slug}</span>'
            '<span class="sep" aria-hidden="true">·</span>'
            '<span class="title-zh">{zh}</span>'
            "</h1>"
        ).format(slug=esc(header_spec["slug"]), zh=esc(header_spec["title_zh"]))
    else:
        title_html = (
            '<h1 class="title"><span class="slug">{slug}</span></h1>'
        ).format(slug=esc(header_spec["slug"]))
    mix = _mix(header_spec["mix"]) if header_spec.get("mix") else ""
    meta_row = ""
    if stats or mix:
        meta_row = (
            '<div class="meta-row">'
            '<div class="stats">{stats}</div>'
            "{mix}"
            "</div>"
        ).format(stats=stats, mix=mix)
    return (
        "<header>"
        '<div class="top-row">'
        '<div class="eyebrow"><span class="dot" aria-hidden="true"></span>{eyebrow}</div>'
        '<div class="top-note">{note}</div>'
        "</div>"
        "{title}"
        "{meta_row}"
        "</header>"
    ).format(
        eyebrow=esc(eyebrow_text),
        note=esc(header_spec["top_note"]),
        title=title_html,
        meta_row=meta_row,
    )


# ---------------------------------------------------------------------------
# Problem / method


def problem_method(pm_spec):
    problem = pm_spec["problem"]
    method = pm_spec["method"]
    return (
        '<section class="pm">'
        '<div class="pm-block pm-problem">'
        '<div class="kicker"><span class="bar"></span>{pk}</div>'
        '<p class="pm-text">{pt}</p>'
        "</div>"
        '<div class="pm-sep" aria-hidden="true"></div>'
        '<div class="pm-block pm-method">'
        '<div class="kicker kicker--accent"><span class="bar"></span>{mk}</div>'
        '<p class="pm-text">{mt}</p>'
        "</div>"
        "</section>"
    ).format(
        pk=esc(problem["kicker"]),
        pt=esc(problem["text"]),
        mk=esc(method["kicker"]),
        mt=esc(method["text"]),
    )


# ---------------------------------------------------------------------------
# Section heads


def section_head(section):
    index = ""
    if section.get("index"):
        index = '<span class="sec-index">{}</span>'.format(esc(section["index"]))
    return (
        '<div class="section-head">'
        "{index}"
        '<span class="kicker"><span class="bar"></span>{kicker}</span>'
        '<span class="sec-line" aria-hidden="true"></span>'
        '<span class="sec-en">{en}</span>'
        "</div>"
    ).format(
        index=index,
        kicker=esc(section["kicker"]),
        en=esc(section["en"]),
    )


# ---------------------------------------------------------------------------
# Flow nodes


def _step_badge(number, right=False):
    cls = "step-badge step-badge--right" if right else "step-badge"
    return '<span class="{}">{}</span>'.format(cls, esc(number))


def _badge(node, right=False):
    if not node.get("step"):
        return ""
    return _step_badge(node["step"], right=right)


def agent_node(node, box):
    return (
        '<div class="node flow-node node-agent" data-node="{slot}" style="{style}">'
        "{badge}"
        '<div class="agent-tile">{icon}</div>'
        '<div class="node-copy"><div class="node-title">{title}</div></div>'
        "</div>"
    ).format(
        slot=esc(node["slot"]),
        style=_box_style(box),
        badge=_badge(node),
        icon=svg.icon_agent(24),
        title=esc(node["title"]),
    )


def run_node(node, box):
    rows = "".join(
        '<div class="run-row"><span class="chk">{icon}</span><span>{text}</span></div>'.format(
            icon=svg.icon_check(16), text=esc(row)
        )
        for row in node["rows"]
    )
    en = ""
    if node.get("en"):
        en = '<span class="run-title-en">{}</span>'.format(esc(node["en"]))
    return (
        '<div class="node flow-node node-run" data-node="{slot}" style="{style}">'
        "{badge}"
        '<div class="browser-bar" aria-hidden="true"><i></i><i></i><i></i></div>'
        '<div class="run-body">'
        '<div class="run-title"><span class="run-title-text">{title}</span>{en}</div>'
        "{rows}"
        "</div>"
        "</div>"
    ).format(
        slot=esc(node["slot"]),
        style=_box_style(box),
        badge=_badge(node, right=True),
        title=esc(node["title"]),
        en=en,
        rows=rows,
    )


def review_node(node, box):
    sub = ""
    if node.get("subtitle"):
        sub = '<div class="node-sub">{}</div>'.format(esc(node["subtitle"]))
    return (
        '<div class="node flow-node node-review" data-node="{slot}" style="{style}">'
        "{badge}"
        '<div class="icon-circle">{icon}</div>'
        '<div class="node-copy"><div class="node-title">{title}</div>{sub}</div>'
        "</div>"
    ).format(
        slot=esc(node["slot"]),
        style=_box_style(box),
        badge=_badge(node),
        icon=svg.icon_person(28),
        title=esc(node["title"]),
        sub=sub,
    )


def fix_node(node, box):
    return (
        '<div class="node flow-node node-fix" data-node="{slot}" style="{style}">'
        "{badge}"
        '<div class="icon-circle">{icon}</div>'
        '<div class="node-copy"><div class="node-title">{title}</div></div>'
        "</div>"
    ).format(
        slot=esc(node["slot"]),
        style=_box_style(box),
        badge=_badge(node),
        icon=svg.icon_wrench(24),
        title=esc(node["title"]),
    )


def card_node(node, box):
    classes = ["node", "flow-node", "node-card"]
    if node.get("tone"):
        classes.append("node-card--{}".format(node["tone"]))
    head_icon = ""
    if node.get("icon"):
        head_icon = '<div class="icon-circle">{}</div>'.format(
            svg.icon(node["icon"], 24)
        )
    en = ""
    if node.get("en"):
        en = '<span class="node-en">{}</span>'.format(esc(node["en"]))
    subtitle = ""
    if node.get("subtitle"):
        subtitle = '<div class="node-sub">{}</div>'.format(esc(node["subtitle"]))
    rows = ""
    if node.get("rows"):
        rows = '<ul class="node-rows">{}</ul>'.format(
            "".join(
                '<li><span class="node-dot" aria-hidden="true"></span>'
                "<span>{}</span></li>".format(esc(row))
                for row in node["rows"]
            )
        )
    return (
        '<div class="{classes}" data-node="{slot}" style="{style}">'
        "{badge}"
        '<div class="node-card-head">{icon}'
        '<div class="node-copy">'
        '<div class="node-title-row"><div class="node-title">{title}</div>{en}</div>'
        "{sub}"
        "</div></div>"
        "{rows}"
        "</div>"
    ).format(
        classes=" ".join(classes),
        slot=esc(node["slot"]),
        style=_box_style(box),
        badge=_badge(node),
        icon=head_icon,
        title=esc(node["title"]),
        en=en,
        sub=subtitle,
        rows=rows,
    )


_NODE_BUILDERS = {
    "agent": agent_node,
    "run": run_node,
    "review": review_node,
    "fix": fix_node,
    "card": card_node,
}


def _legend_item(item):
    kind = item["kind"]
    if kind == "person":
        marker = '<span class="lg-circ">{}</span>'.format(svg.icon_person(16))
    elif kind == "agent":
        marker = '<span class="lg-tile">{}</span>'.format(svg.icon_agent(16))
    elif kind == "flow":
        marker = svg.icon_arrow()
    elif kind == "loop":
        marker = svg.icon_arrow_dashed()
    elif kind == "diamond":
        marker = '<span class="lg-dia" aria-hidden="true"></span>'
    elif kind == "card":
        marker = '<span class="lg-card" aria-hidden="true"></span>'
    else:
        raise ValueError("unknown legend kind: {!r}".format(kind))
    return '<div class="lg">{}{}</div>'.format(marker, esc(item["label"]))


def _legend_html(legend_spec):
    legend_items = "".join(_legend_item(item) for item in legend_spec)
    return '<div class="legend-row"><div class="legend">{}</div></div>'.format(
        legend_items
    )


def _note_html(note):
    return (
        '<div class="flow-note">'
        '<span class="pill">'
        "{icon}"
        '<span class="pill-text"><b>{title}</b>{space}{text}</span>'
        "</span>"
        "</div>"
    ).format(
        icon=svg.icon_shield(20),
        title=esc(note["title"]),
        space=FULLWIDTH_SPACE,
        text=esc(note["text"]),
    )


def flow_section(flow_spec):
    layout = flow_spec["layout"]
    nodes_by_slot = layout["nodes"]
    rendered_nodes = []
    for node in flow_spec["nodes"]:
        kind = node["kind"]
        if kind not in _NODE_BUILDERS:
            raise ValueError("unknown node kind: {!r}".format(kind))
        box = nodes_by_slot[node["slot"]]
        rendered_nodes.append(_NODE_BUILDERS[kind](node, box))

    diamond = layout["diamond"]
    diamond_box = {
        "left": diamond["cx"] - 80,
        "top": diamond["cy"] - 24,
        "width": 160,
        "height": 48,
    }
    diamond_label = (
        '<div class="diamond-label" style="{}">{}</div>'
    ).format(_box_style(diamond_box), esc(flow_spec["diamond"]["label"]))

    labels = []
    for label in flow_spec["labels"]:
        slot = label["slot"]
        pos = layout["labels"][slot]
        labels.append(
            '<div class="flow-label flow-label--{slot}" style="{style}">{text}</div>'.format(
                slot=esc(slot), style=_pos_style(pos), text=esc(label["text"])
            )
        )

    flow_wrap = (
        '<div class="flow-wrap" style="width:{};height:{};">'
        "{layer}{nodes}{diamond_label}{labels}"
        "</div>"
    ).format(
        _px(layout["width"]),
        _px(layout["height"]),
        layer=svg.flow_layer(layout),
        nodes="".join(rendered_nodes),
        diamond_label=diamond_label,
        labels="".join(labels),
    )

    return (
        '<section class="flow-section">'
        "{head}{wrap}{note}{legend}"
        "</section>"
    ).format(
        head=section_head(flow_spec["section"]),
        wrap=flow_wrap,
        note=_note_html(flow_spec["note"]),
        legend=_legend_html(flow_spec["legend"]),
    )


# ---------------------------------------------------------------------------
# Declarative graph flow


def _diamond_label_box(diamond):
    radius = float(diamond["radius"])
    radius_x = radius * 0.8
    radius_y = radius * 0.42
    return {
        "left": diamond["cx"] - radius_x,
        "top": diamond["cy"] - radius_y,
        "width": radius_x * 2,
        "height": radius_y * 2,
    }


def graph_section(graph_spec):
    layout = graph_spec["layout"]
    diamonds = layout.get("diamonds", {})
    rendered_nodes = []
    diamond_labels = []
    for node in graph_spec["nodes"]:
        kind = node["kind"]
        slot = node["slot"]
        if kind == "decision":
            if slot not in diamonds:
                raise ValueError(
                    "decision node {!r} has no diamond geometry".format(slot)
                )
            diamond_labels.append(
                '<div class="diamond-label" style="{style}">{text}</div>'.format(
                    style=_box_style(_diamond_label_box(diamonds[slot])),
                    text=esc(node["label"]),
                )
            )
            continue
        if kind not in _NODE_BUILDERS:
            raise ValueError("unknown graph node kind: {!r}".format(kind))
        if slot not in layout["nodes"]:
            raise ValueError("node {!r} has no box geometry".format(slot))
        rendered_nodes.append(_NODE_BUILDERS[kind](node, layout["nodes"][slot]))

    labels = []
    for label in layout.get("labels", []):
        classes = ["flow-label"]
        if label.get("variant"):
            classes.append("flow-label--{}".format(label["variant"]))
        labels.append(
            '<div class="{classes}" style="{style}">{text}</div>'.format(
                classes=" ".join(classes),
                style=_pos_style(label),
                text=esc(label["text"]),
            )
        )

    flow_wrap = (
        '<div class="flow-wrap" style="width:{};height:{};">'
        "{layer}{nodes}{diamond_labels}{labels}"
        "</div>"
    ).format(
        _px(layout["width"]),
        _px(layout["height"]),
        layer=svg.graph_layer(layout),
        nodes="".join(rendered_nodes),
        diamond_labels="".join(diamond_labels),
        labels="".join(labels),
    )

    note = _note_html(graph_spec["note"]) if graph_spec.get("note") else ""
    legend = (
        _legend_html(graph_spec["legend"]) if graph_spec.get("legend") else ""
    )
    return (
        '<section class="flow-section graph-section">'
        "{head}{wrap}{note}{legend}"
        "</section>"
    ).format(
        head=section_head(graph_spec["section"]),
        wrap=flow_wrap,
        note=note,
        legend=legend,
    )


# ---------------------------------------------------------------------------
# Pipeline (linear flow driven by flex layout)


def _pnode_head(node, icon_size=24):
    icon = ""
    if node.get("icon"):
        icon = '<span class="ic-icon">{}</span>'.format(svg.icon(node["icon"], icon_size))
    en = ""
    if node.get("en"):
        en = '<span class="pnode-en">{}</span>'.format(esc(node["en"]))
    return (
        '<div class="pnode-head">{icon}'
        '<div class="pnode-titles"><div class="pnode-title">{title}</div>{en}</div>'
        "</div>"
    ).format(icon=icon, title=esc(node["title"]), en=en)


def _pipeline_node(node):
    kind = node["kind"]
    classes = ["pipeline-node", "pipeline-node--{}".format(kind)]
    if node.get("wide"):
        classes.append("pipeline-node--wide")
    if node.get("tone"):
        classes.append("pipeline-node--{}".format(node["tone"]))
    subtitle = ""
    if node.get("subtitle"):
        subtitle = '<div class="pnode-sub">{}</div>'.format(esc(node["subtitle"]))
    if kind == "list":
        rows = "".join(
            '<li><span class="pnode-mark" aria-hidden="true"></span>'
            "<span>{}</span></li>".format(esc(row))
            for row in node["rows"]
        )
        body = '{head}{sub}<ul class="pnode-rows">{rows}</ul>'.format(
            head=_pnode_head(node), sub=subtitle, rows=rows
        )
    elif kind == "agent":
        tile = '<div class="agent-tile">{}</div>'.format(svg.icon_agent(24))
        body = '{tile}<div class="pnode-title">{title}</div>{sub}'.format(
            tile=tile, title=esc(node["title"]), sub=subtitle
        )
    elif kind == "card":
        body = "{head}{sub}".format(head=_pnode_head(node), sub=subtitle)
    else:
        raise ValueError("unknown pipeline node kind: {!r}".format(kind))
    return '<div class="{classes}" data-node="{slot}">{body}</div>'.format(
        classes=" ".join(classes), slot=esc(node["slot"]), body=body
    )


def pipeline_section(pipeline_spec):
    nodes = pipeline_spec["nodes"]
    if len(nodes) < 2:
        raise ValueError("pipeline needs at least two nodes")
    arrows = pipeline_spec.get("arrows", [])
    if arrows and len(arrows) != len(nodes) - 1:
        raise ValueError("pipeline arrows must match node gaps")
    pieces = []
    for index, node in enumerate(nodes):
        pieces.append(_pipeline_node(node))
        if index < len(nodes) - 1:
            arrow = arrows[index] if arrows else {}
            label = ""
            if arrow.get("label"):
                label = '<span class="pipeline-arrow-label">{}</span>'.format(
                    esc(arrow["label"])
                )
            pieces.append(
                '<div class="pipeline-arrow" aria-hidden="true">{}{}</div>'.format(
                    svg.icon_arrow(), label
                )
            )
    note = _note_html(pipeline_spec["note"]) if pipeline_spec.get("note") else ""
    legend = (
        _legend_html(pipeline_spec["legend"]) if pipeline_spec.get("legend") else ""
    )
    return (
        '<section class="block pipeline-section">'
        "{head}"
        '<div class="pipeline">{pieces}</div>'
        "{note}{legend}"
        "</section>"
    ).format(
        head=section_head(pipeline_spec["section"]),
        pieces="".join(pieces),
        note=note,
        legend=legend,
    )


# ---------------------------------------------------------------------------
# Card grid (overview groups, method cards, principles)


def _info_card(card):
    classes = ["info-card"]
    if card.get("tone"):
        classes.append("info-card--{}".format(card["tone"]))
    icon = ""
    if card.get("icon"):
        icon = '<span class="ic-icon">{}</span>'.format(svg.icon(card["icon"], 24))
    en = ""
    if card.get("en"):
        en = '<div class="ic-en">{}</div>'.format(esc(card["en"]))
    badge = ""
    if card.get("badge"):
        badge = '<span class="ic-badge">{}</span>'.format(esc(card["badge"]))
    value = ""
    if card.get("value"):
        value_label = ""
        if card.get("value_label"):
            value_label = '<span class="ic-value-label">{}</span>'.format(
                esc(card["value_label"])
            )
        value = (
            '<div class="ic-value-row"><span class="ic-value">{}</span>{}</div>'
        ).format(esc(card["value"]), value_label)
    text = ""
    if card.get("text"):
        text = '<p class="ic-text">{}</p>'.format(esc(card["text"]))
    chips = ""
    if card.get("chips"):
        chips = '<div class="ic-chips">{}</div>'.format(
            "".join('<span class="chip">{}</span>'.format(esc(chip)) for chip in card["chips"])
        )
    meta = ""
    if card.get("meta"):
        meta = '<div class="ic-meta">{}</div>'.format(
            "".join("<span>{}</span>".format(esc(item)) for item in card["meta"])
        )
    return (
        '<div class="{classes}">'
        '<div class="ic-head">{icon}'
        '<div class="ic-titles"><div class="ic-title">{title}</div>{en}</div>'
        "{badge}"
        "</div>"
        "{value}{text}{chips}{meta}"
        "</div>"
    ).format(
        classes=" ".join(classes),
        icon=icon,
        title=esc(card["title"]),
        en=en,
        badge=badge,
        value=value,
        text=text,
        chips=chips,
        meta=meta,
    )


def card_grid_section(grid_spec):
    columns = int(grid_spec.get("columns", 2))
    if columns not in (2, 3, 4):
        raise ValueError("card_grid columns must be 2, 3 or 4")
    cards = "".join(_info_card(card) for card in grid_spec["cards"])
    return (
        '<section class="block cards-section">'
        "{head}"
        '<div class="card-grid card-grid--{columns}">{cards}</div>'
        "</section>"
    ).format(
        head=section_head(grid_spec["section"]),
        columns=columns,
        cards=cards,
    )


# ---------------------------------------------------------------------------
# Two-column comparison


def _compare_column(column):
    tone = column.get("tone", "muted")
    mark_kind = "ok" if tone == "accent" else "bad"
    head_icon = svg.icon(column.get("icon", "check" if tone == "accent" else "x"), 16)
    items = "".join(
        '<li><span class="mark mark--{kind}">{icon}</span>'
        '<span class="limit-text">{text}</span></li>'.format(
            kind=mark_kind, icon=head_icon, text=esc(item)
        )
        for item in column["items"]
    )
    return (
        '<div class="compare-col compare-col--{tone}">'
        '<div class="limit-head">'
        '<span class="mark mark--{kind}">{icon}</span>'
        '<span class="limit-title">{title}</span>'
        '<span class="limit-en">{en}</span>'
        "</div>"
        '<ul class="limit-list">{items}</ul>'
        "</div>"
    ).format(
        tone=esc(tone),
        kind=mark_kind,
        icon=head_icon,
        title=esc(column["title"]),
        en=esc(column["en"]),
        items=items,
    )


def compare_section(compare_spec):
    columns = compare_spec["columns"]
    if len(columns) != 2:
        raise ValueError("compare needs exactly two columns")
    return (
        '<section class="block compare-section">'
        "{head}"
        '<div class="compare">{columns}</div>'
        "</section>"
    ).format(
        head=section_head(compare_spec["section"]),
        columns="".join(_compare_column(column) for column in columns),
    )


# ---------------------------------------------------------------------------
# Swimlanes (three zones with arrows and return path)


def _lane(lane):
    tone = lane.get("tone", "human")
    icon = svg.icon(lane.get("icon", "person"), 24)
    items = "".join(
        '<li><span class="lane-bullet" aria-hidden="true"></span>'
        "<span>{}</span></li>".format(esc(item))
        for item in lane["items"]
    )
    return (
        '<div class="lane lane--{tone}">'
        '<div class="lane-head">'
        '<span class="lane-icon lane-icon--{tone}">{icon}</span>'
        '<div class="lane-titles"><div class="lane-title">{title}</div>'
        '<div class="lane-en">{en}</div></div>'
        "</div>"
        '<ul class="lane-list">{items}</ul>'
        "</div>"
    ).format(
        tone=esc(tone),
        icon=icon,
        title=esc(lane["title"]),
        en=esc(lane["en"]),
        items=items,
    )


def swimlanes_section(lanes_spec):
    lanes = lanes_spec["lanes"]
    if len(lanes) != 3:
        raise ValueError("swimlanes needs exactly three lanes")
    pieces = []
    for index, lane in enumerate(lanes):
        pieces.append(_lane(lane))
        if index < len(lanes) - 1:
            pieces.append(
                '<div class="lane-arrow" aria-hidden="true">{}</div>'.format(
                    svg.icon_arrow()
                )
            )
    return_path = ""
    if lanes_spec.get("return_label"):
        return_path = (
            '<div class="lane-return-wrap">{svg}'
            '<span class="lane-return-label">{label}</span>'
            "</div>"
        ).format(
            svg=svg.lane_return_layer(),
            label=esc(lanes_spec["return_label"]),
        )
    return (
        '<section class="block lanes-section">'
        "{head}"
        '<div class="lanes">{pieces}</div>'
        "{return_path}"
        "</section>"
    ).format(
        head=section_head(lanes_spec["section"]),
        pieces="".join(pieces),
        return_path=return_path,
    )


# ---------------------------------------------------------------------------
# Attention timeline


def _timeline_step(step):
    level = int(step.get("level", 1))
    if level < 1 or level > 3:
        raise ValueError("timeline level must be 1..3")
    pips = "".join(
        '<span class="tl-pip{on}" aria-hidden="true"></span>'.format(
            on=" tl-pip--on" if index < level else ""
        )
        for index in range(3)
    )
    en = ""
    if step.get("en"):
        en = '<span class="tl-en">{}</span>'.format(esc(step["en"]))
    return (
        '<div class="tl-step">'
        '<div class="tl-top"><span class="tl-phase">{phase}</span>{en}</div>'
        '<div class="tl-title">{title}</div>'
        '<div class="tl-text">{text}</div>'
        '<div class="tl-meter">{pips}</div>'
        "</div>"
    ).format(
        phase=esc(step["phase"]),
        en=en,
        title=esc(step["title"]),
        text=esc(step["text"]),
        pips=pips,
    )


def timeline_section(timeline_spec):
    steps = timeline_spec["steps"]
    if not steps:
        raise ValueError("timeline needs at least one step")
    pieces = []
    for index, step in enumerate(steps):
        pieces.append(_timeline_step(step))
        if index < len(steps) - 1:
            pieces.append(
                '<div class="tl-arrow" aria-hidden="true">{}</div>'.format(
                    svg.icon_arrow()
                )
            )
    return (
        '<section class="block timeline-section">'
        "{head}"
        '<div class="timeline">{pieces}</div>'
        "</section>"
    ).format(
        head=section_head(timeline_spec["section"]),
        pieces="".join(pieces),
    )


# ---------------------------------------------------------------------------
# Panel (structured items, counterexamples, measurement list)


def _panel_item(item):
    meta = ""
    if item.get("meta"):
        meta = '<div class="panel-item-meta">{}</div>'.format(esc(item["meta"]))
    text_cls = "panel-item-text"
    if item.get("lang") == "zh":
        text_cls += " panel-item-text--zh"
    note = ""
    if item.get("note"):
        note = '<div class="panel-item-note">{}</div>'.format(esc(item["note"]))
    return (
        '<div class="panel-item">'
        '<div class="panel-item-title">{title}</div>'
        "{meta}"
        '<div class="{text_cls}">{text}</div>'
        "{note}"
        "</div>"
    ).format(
        title=esc(item["title"]),
        meta=meta,
        text_cls=text_cls,
        text=esc(item["text"]),
        note=note,
    )


def panel_section(panel_spec):
    columns = int(panel_spec.get("columns", 1))
    if columns not in (1, 2):
        raise ValueError("panel columns must be 1 or 2")
    tone = panel_spec.get("tone", "default")
    items = "".join(_panel_item(item) for item in panel_spec["items"])
    return (
        '<section class="block panel-section">'
        "{head}"
        '<div class="panel panel--{tone}">'
        '<div class="panel-items panel-items--{columns}">{items}</div>'
        "</div>"
        "</section>"
    ).format(
        head=section_head(panel_spec["section"]),
        tone=esc(tone),
        columns=columns,
        items=items,
    )


# ---------------------------------------------------------------------------
# Callouts (notes, traps, boundary notes)


def _callout(item):
    tone = item.get("tone", "neutral")
    icon = svg.icon(item.get("icon", "info"), 20)
    head = '<span class="callout-title">{}</span>'.format(esc(item["title"]))
    if item.get("en"):
        head += '<span class="callout-en">{}</span>'.format(esc(item["en"]))
    text = ""
    if item.get("text"):
        text = '<div class="callout-text">{}</div>'.format(esc(item["text"]))
    note = ""
    if item.get("note"):
        note = '<div class="callout-note">{}</div>'.format(esc(item["note"]))
    return (
        '<div class="callout callout--{tone}">'
        '<span class="callout-icon">{icon}</span>'
        '<div class="callout-body">'
        '<div class="callout-head">{head}</div>'
        "{text}{note}"
        "</div>"
        "</div>"
    ).format(
        tone=esc(tone),
        icon=icon,
        head=head,
        text=text,
        note=note,
    )


def callouts_section(callouts_spec):
    columns = int(callouts_spec.get("columns", 1))
    if columns not in (1, 2):
        raise ValueError("callouts columns must be 1 or 2")
    items = "".join(_callout(item) for item in callouts_spec["items"])
    head = section_head(callouts_spec["section"]) if callouts_spec.get("section") else ""
    return (
        '<section class="block callouts-section">'
        "{head}"
        '<div class="callouts callouts--{columns}">{items}</div>'
        "</section>"
    ).format(head=head, columns=columns, items=items)


# ---------------------------------------------------------------------------
# Quotes


def quote_card(item):
    qtext_cls = "qtext qtext--zh" if item.get("lang") == "zh" else "qtext"
    tier_cls = "tier tier--first" if item.get("tier_kind") == "first" else "tier"
    if item.get("wide"):
        note = ""
        if item.get("note"):
            note = '<span class="qnote qnote--wide">{}</span>'.format(esc(item["note"]))
        return (
            '<div class="quote quote--wide">'
            '<div class="qmark" aria-hidden="true">“</div>'
            '<div class="{qtext_cls}">{text}</div>'
            '<div class="qmeta">'
            '<div class="qmeta-line">'
            '<span class="who">{who}</span>'
            '<span class="{tier_cls}">{tier}</span>'
            "</div>"
            '<span class="src">{src}</span>'
            "{note}"
            "</div>"
            "</div>"
        ).format(
            qtext_cls=qtext_cls,
            text=esc(item["text"]),
            who=esc(item["who"]),
            tier_cls=tier_cls,
            tier=esc(item["tier"]),
            src=esc(item["source"]),
            note=note,
        )
    note = ""
    if item.get("note"):
        note = '<div class="qnote">{}</div>'.format(esc(item["note"]))
    return (
        '<div class="quote">'
        '<div class="qmark" aria-hidden="true">“</div>'
        '<div class="{qtext_cls}">{text}</div>'
        '<div class="qmeta">'
        '<span class="who">{who}</span>'
        '<span class="{tier_cls}">{tier}</span>'
        '<span class="src">{src}</span>'
        "</div>"
        "{note}"
        "</div>"
    ).format(
        qtext_cls=qtext_cls,
        text=esc(item["text"]),
        who=esc(item["who"]),
        tier_cls=tier_cls,
        tier=esc(item["tier"]),
        src=esc(item["source"]),
        note=note,
    )


def quotes_section(quotes_spec):
    cards = "".join(quote_card(item) for item in quotes_spec["items"])
    return (
        '<section class="quotes-section">'
        "{head}"
        '<div class="quotes-grid">{cards}</div>'
        "</section>"
    ).format(head=section_head(quotes_spec["section"]), cards=cards)


# ---------------------------------------------------------------------------
# Limits


def _limit_column(column, mark_kind, icon):
    mark_cls = "mark mark--{}".format(mark_kind)
    items = "".join(
        '<li><span class="{mark}">{icon}</span>'
        '<span class="limit-text">{text}</span></li>'.format(
            mark=mark_cls, icon=icon, text=esc(item)
        )
        for item in column["items"]
    )
    return (
        '<div class="limit-col">'
        '<div class="limit-head">'
        '<span class="{mark}">{icon}</span>'
        '<span class="limit-title">{title}</span>'
        '<span class="limit-en">{en}</span>'
        "</div>"
        '<ul class="limit-list">{items}</ul>'
        "</div>"
    ).format(
        mark=mark_cls,
        icon=icon,
        title=esc(column["title"]),
        en=esc(column["en"]),
        items=items,
    )


def limits_section(limits_spec):
    conditions = _limit_column(limits_spec["conditions"], "ok", svg.icon_check(16))
    failures = _limit_column(limits_spec["failures"], "bad", svg.icon_x(16))
    return (
        '<section class="limits-section">'
        "{head}"
        '<div class="limits">{conditions}{failures}</div>'
        "</section>"
    ).format(
        head=section_head(limits_spec["section"]),
        conditions=conditions,
        failures=failures,
    )


# ---------------------------------------------------------------------------
# Footer


def footer(footer_spec):
    return (
        '<footer class="foot">'
        '<span class="foot-left">{left}</span>'
        '<span class="foot-right">{right}</span>'
        "</footer>"
    ).format(left=esc(footer_spec["left"]), right=esc(footer_spec["right"]))


# ---------------------------------------------------------------------------
# Composition


BLOCK_RENDERERS = {
    "graph": graph_section,
    "pipeline": pipeline_section,
    "card_grid": card_grid_section,
    "compare": compare_section,
    "swimlanes": swimlanes_section,
    "timeline": timeline_section,
    "panel": panel_section,
    "callouts": callouts_section,
    "quotes": quotes_section,
    "limits": limits_section,
    "flow": flow_section,
}
BLOCK_KINDS = tuple(BLOCK_RENDERERS)


def render_block(block):
    if not isinstance(block, dict):
        raise ValueError("section block must be a dict")
    kind = block.get("kind")
    if kind not in BLOCK_RENDERERS:
        raise ValueError("unknown block kind: {!r}".format(kind))
    return BLOCK_RENDERERS[kind](block)


def compose_sheet(spec):
    if "sections" in spec:
        parts = [header(spec["header"]), rule()]
        if spec.get("problem_method"):
            parts.extend([problem_method(spec["problem_method"]), rule()])
        parts.extend(render_block(block) for block in spec["sections"])
        parts.append(footer(spec["footer"]))
        return sheet("\n".join(parts))
    parts = [
        header(spec["header"]),
        rule(),
        problem_method(spec["problem_method"]),
        rule(),
        flow_section(spec["flow"]),
        quotes_section(spec["quotes"]),
        limits_section(spec["limits"]),
        footer(spec["footer"]),
    ]
    return sheet("\n".join(parts))
