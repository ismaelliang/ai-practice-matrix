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


def _mix(mix):
    segments = mix["segments"]
    total = sum(segment["count"] for segment in segments)
    bars = []
    for segment in segments:
        tone = segment["tone"]
        if tone not in ("accent", "secondary", "neutral"):
            raise ValueError("unknown mix segment tone: {!r}".format(tone))
        grow = 0 if total == 0 else float(segment["count"]) / total
        # flex-grow carries the data-driven share; CSS owns the colours.
        bars.append(
            '<i class="mix-seg mix-seg--{}" style="flex-grow:{:.6f}"></i>'.format(
                tone, grow
            )
        )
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
    stats = "".join(_stat(stat) for stat in header_spec["stats"])
    return (
        "<header>"
        '<div class="top-row">'
        '<div class="eyebrow"><span class="dot" aria-hidden="true"></span>{eyebrow}</div>'
        '<div class="top-note">{note}</div>'
        "</div>"
        '<h1 class="title">'
        '<span class="slug">{slug}</span>'
        '<span class="sep" aria-hidden="true">·</span>'
        '<span class="title-zh">{zh}</span>'
        "</h1>"
        '<div class="meta-row">'
        '<div class="stats">{stats}</div>'
        "{mix}"
        "</div>"
        "</header>"
    ).format(
        eyebrow=esc(eyebrow_text),
        note=esc(header_spec["top_note"]),
        slug=esc(header_spec["slug"]),
        zh=esc(header_spec["title_zh"]),
        stats=stats,
        mix=_mix(header_spec["mix"]),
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
        '{index}'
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
        badge=_step_badge(node["step"]),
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
        badge=_step_badge(node["step"], right=True),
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
        badge=_step_badge(node["step"]),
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
        badge=_step_badge(node["step"]),
        icon=svg.icon_wrench(24),
        title=esc(node["title"]),
    )


_NODE_BUILDERS = {
    "agent": agent_node,
    "run": run_node,
    "review": review_node,
    "fix": fix_node,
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
    else:
        raise ValueError("unknown legend kind: {!r}".format(kind))
    return '<div class="lg">{}{}</div>'.format(marker, esc(item["label"]))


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

    note = flow_spec["note"]
    flow_note = (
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

    legend_items = "".join(_legend_item(item) for item in flow_spec["legend"])
    legend = '<div class="legend-row"><div class="legend">{}</div></div>'.format(
        legend_items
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
        note=flow_note,
        legend=legend,
    )


# ---------------------------------------------------------------------------
# Quotes


def quote_card(item):
    qtext_cls = "qtext qtext--zh" if item.get("lang") == "zh" else "qtext"
    tier_cls = "tier tier--first" if item.get("tier_kind") == "first" else "tier"
    if item.get("wide"):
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
            "</div>"
            "</div>"
        ).format(
            qtext_cls=qtext_cls,
            text=esc(item["text"]),
            who=esc(item["who"]),
            tier_cls=tier_cls,
            tier=esc(item["tier"]),
            src=esc(item["source"]),
        )
    return (
        '<div class="quote">'
        '<div class="qmark" aria-hidden="true">“</div>'
        '<div class="{qtext_cls}">{text}</div>'
        '<div class="qmeta">'
        '<span class="who">{who}</span>'
        '<span class="{tier_cls}">{tier}</span>'
        '<span class="src">{src}</span>'
        "</div>"
        "</div>"
    ).format(
        qtext_cls=qtext_cls,
        text=esc(item["text"]),
        who=esc(item["who"]),
        tier_cls=tier_cls,
        tier=esc(item["tier"]),
        src=esc(item["source"]),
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


def compose_sheet(spec):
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
