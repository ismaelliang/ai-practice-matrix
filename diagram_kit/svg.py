"""Inline SVG builders. All colour and stroke styling lives in style.css."""

from . import tokens
from .tokens import ICON_SIZES

SVG_NS = "http://www.w3.org/2000/svg"


def _check_size(size):
    if size not in ICON_SIZES:
        raise ValueError("icon size {!r} is outside ICON_SIZES".format(size))
    return size


def _icon(name, size, body, extra_class=None):
    size = _check_size(size)
    classes = ["icon", "icon-{}".format(size)]
    if extra_class:
        classes.append(extra_class)
    return (
        '<svg class="{classes}" data-icon="{name}" viewBox="0 0 24 24" '
        'aria-hidden="true" focusable="false">{body}</svg>'
    ).format(classes=" ".join(classes), name=name, body=body)


def icon_agent(size=24):
    """Eight-ray starburst used for the agent tile and legend."""
    return _icon(
        "agent",
        size,
        '<path d="M12 2v20M2 12h20M4.9 4.9l14.2 14.2M19.1 4.9L4.9 19.1"/>',
    )


def icon_person(size=28):
    return _icon(
        "person",
        size,
        '<circle cx="12" cy="8" r="4"/>'
        '<path d="M4.5 20.5c1.1-3.8 3.8-5.8 7.5-5.8s6.4 2 7.5 5.8"/>',
    )


def icon_wrench(size=24):
    return _icon(
        "wrench",
        size,
        '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77'
        'a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91'
        'a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    )


def icon_check(size=16):
    return _icon("check", size, '<path d="M5 12.5l4.5 4.5L19 7"/>')


def icon_x(size=16):
    return _icon("x", size, '<path d="M6 6l12 12M18 6L6 18"/>')


def icon_shield(size=20):
    return _icon(
        "shield",
        size,
        '<path d="M12 2.5l7.5 3v5.8c0 4.8-3 8.5-7.5 10.2'
        '-4.5-1.7-7.5-5.4-7.5-10.2V5.5z"/>'
        '<path d="M8.5 11.8l2.5 2.5 4.8-5.1"/>',
    )


def icon_target(size=24):
    return _icon(
        "target",
        size,
        '<circle cx="12" cy="12" r="8.5"/>'
        '<circle cx="12" cy="12" r="4"/>'
        '<circle cx="12" cy="12" r="0.6"/>',
    )


def icon_doc(size=24):
    return _icon(
        "doc",
        size,
        '<path d="M6 3.5h8l4 4v13H6z"/>'
        '<path d="M14 3.5v4h4"/>'
        '<path d="M9 12h6M9 15.5h6M9 8.5h3"/>',
    )


def icon_play(size=24):
    return _icon(
        "play",
        size,
        '<rect x="3.5" y="4.5" width="17" height="15" rx="2"/>'
        '<path d="M10 9l5 3-5 3z"/>',
    )


def icon_bolt(size=24):
    return _icon(
        "bolt",
        size,
        '<path d="M13 2.5L5 13.5h6l-1 8 8-11h-6z"/>',
    )


def icon_branch(size=24):
    return _icon(
        "branch",
        size,
        '<circle cx="6.5" cy="5.5" r="2.5"/>'
        '<circle cx="6.5" cy="18.5" r="2.5"/>'
        '<circle cx="17.5" cy="8" r="2.5"/>'
        '<path d="M6.5 8v8M17.5 10.5c0 4-11 2-11 5.5"/>',
    )


def icon_layers(size=24):
    return _icon(
        "layers",
        size,
        '<path d="M12 3.5l8.5 4.5-8.5 4.5L3.5 8z"/>'
        '<path d="M3.5 12.5L12 17l8.5-4.5"/>'
        '<path d="M3.5 16.5L12 21l8.5-4.5"/>',
    )


def icon_clock(size=24):
    return _icon(
        "clock",
        size,
        '<circle cx="12" cy="12" r="8.5"/>'
        '<path d="M12 7.5V12l3.5 2.5"/>',
    )


def icon_alert(size=24):
    return _icon(
        "alert",
        size,
        '<path d="M12 3.5L21.5 20h-19z"/>'
        '<path d="M12 9.5v4.5M12 17h0.01"/>',
    )


def icon_building(size=24):
    return _icon(
        "building",
        size,
        '<path d="M4.5 20.5V5.5h9v15M13.5 10.5h6v10"/>'
        '<path d="M7.5 8.5h3M7.5 12h3M7.5 15.5h3M16.5 13.5h0.01M16.5 17h0.01"/>',
    )


def icon_info(size=20):
    return _icon(
        "info",
        size,
        '<circle cx="12" cy="12" r="8.5"/>'
        '<path d="M12 11v5.5M12 8h0.01"/>',
    )


def icon_flag(size=24):
    return _icon(
        "flag",
        size,
        '<path d="M6 21V4"/>'
        '<path d="M6 4.5h11l-2.5 4L17 13H6"/>',
    )


def icon_search(size=24):
    return _icon(
        "search",
        size,
        '<circle cx="10.5" cy="10.5" r="6.5"/>'
        '<path d="M15.5 15.5L21 21"/>',
    )


def icon_gauge(size=24):
    return _icon(
        "gauge",
        size,
        '<path d="M4 17a8 8 0 0116 0"/>'
        '<path d="M12 17l4-5"/>'
        '<path d="M5.5 20h13"/>',
    )


_NAMED_ICONS = {
    "agent": icon_agent,
    "person": icon_person,
    "wrench": icon_wrench,
    "check": icon_check,
    "x": icon_x,
    "shield": icon_shield,
    "target": icon_target,
    "doc": icon_doc,
    "play": icon_play,
    "bolt": icon_bolt,
    "branch": icon_branch,
    "layers": icon_layers,
    "clock": icon_clock,
    "alert": icon_alert,
    "building": icon_building,
    "info": icon_info,
    "flag": icon_flag,
    "search": icon_search,
    "gauge": icon_gauge,
}


def icon(name, size=24):
    """Render a named icon from the shared icon set."""
    if name not in _NAMED_ICONS:
        raise ValueError("unknown icon: {!r}".format(name))
    return _NAMED_ICONS[name](size)


def icon_names():
    return tuple(_NAMED_ICONS)


def _arrow_body():
    return '<path d="M1 8h18"/><path d="M19 2.5L24.5 8L19 13.5"/>'


def icon_arrow(extra_class=None):
    """Horizontal arrow glyph used in the legend; sized 28x16 by CSS."""
    classes = ["icon", "icon-arrow"]
    if extra_class:
        classes.append(extra_class)
    return (
        '<svg class="{classes}" data-icon="arrow" viewBox="0 0 28 16" '
        'aria-hidden="true" focusable="false">{body}</svg>'
    ).format(classes=" ".join(classes), body=_arrow_body())


def icon_arrow_dashed():
    return icon_arrow(extra_class="icon--dashed")


def _fmt(value):
    return str(int(value)) if float(value).is_integer() else ("%g" % value)


def _arrow_right(x0, x1, y, gap_head):
    """Return line and open arrowhead paths for a rightward arrow tip at x1."""
    base = x1 - gap_head
    line = "M {} {} H {}".format(_fmt(x0), _fmt(y), _fmt(base))
    head = "M {} {} L {} {} L {} {}".format(
        _fmt(base), _fmt(y - 7), _fmt(x1), _fmt(y), _fmt(base), _fmt(y + 7)
    )
    return line, head


def _arrow_down(x, y0, y1, gap_head):
    base = y1 - gap_head
    line = "M {} {} V {}".format(_fmt(x), _fmt(y0), _fmt(base))
    head = "M {} {} L {} {} L {} {}".format(
        _fmt(x - 7), _fmt(base), _fmt(x), _fmt(y1), _fmt(x + 7), _fmt(base)
    )
    return line, head


def _arrow_up(x, y0, y1, gap_head):
    """Arrow travelling upward; y1 is the tip (smaller coordinate)."""
    base = y1 + gap_head
    line = "M {} {} V {}".format(_fmt(x), _fmt(y0), _fmt(base))
    head = "M {} {} L {} {} L {} {}".format(
        _fmt(x - 7), _fmt(base), _fmt(x), _fmt(y1), _fmt(x + 7), _fmt(base)
    )
    return line, head


def flow_layer(layout):
    """Build the flow connectors, decision diamond and failure loop.

    All geometry comes from the spec layout; stroke colours and widths come
    from CSS classes.
    """
    width = layout["width"]
    height = layout["height"]
    main_y = layout["main_y"]
    gap = layout["arrow_gap"]
    head = layout.get("arrow_head", 8)
    nodes = layout["nodes"]
    diamond = layout["diamond"]
    cx, cy, radius = diamond["cx"], diamond["cy"], diamond["radius"]

    agent = nodes["agent"]
    run = nodes["run"]
    review = nodes["review"]
    fix = nodes["fix"]

    agent_right = agent["left"] + agent["width"]
    run_left = run["left"]
    run_right = run_left + run["width"]
    run_bottom = run["top"] + run["height"]
    review_left = review["left"]
    fix_top = fix["top"]
    fix_left = fix["left"]
    loop_y = fix["top"] + fix["height"] / 2.0
    loop_x = layout["loop_x"]

    main_parts = []
    # 1 -> 2
    line, tip = _arrow_right(agent_right + gap, run_left - gap, main_y, head)
    main_parts.extend([line, tip])
    # 2 -> diamond
    line, tip = _arrow_right(run_right + gap, cx - radius - gap, main_y, head)
    main_parts.extend([line, tip])
    # diamond -> 3 (yes)
    line, tip = _arrow_right(cx + radius + gap, review_left - gap, main_y, head)
    main_parts.extend([line, tip])
    # diamond -> 4 (no)
    line, tip = _arrow_down(cx, cy + radius + gap, fix_top - gap, head)
    main_parts.extend([line, tip])

    main_paths = "".join('<path d="{}"/>'.format(part) for part in main_parts)

    diamond_path = "M {cx} {top} L {right} {cy} L {cx} {bottom} L {left} {cy} Z".format(
        cx=_fmt(cx),
        top=_fmt(cy - radius),
        right=_fmt(cx + radius),
        cy=_fmt(cy),
        bottom=_fmt(cy + radius),
        left=_fmt(cx - radius),
    )

    loop_start_y = loop_y
    loop_tip_y = run_bottom + gap
    loop_line = "M {} {} H {} V {}".format(
        _fmt(fix_left),
        _fmt(loop_start_y),
        _fmt(loop_x),
        _fmt(loop_tip_y + head),
    )
    loop_head = "M {} {} L {} {} L {} {}".format(
        _fmt(loop_x - 7),
        _fmt(loop_tip_y + head),
        _fmt(loop_x),
        _fmt(loop_tip_y),
        _fmt(loop_x + 7),
        _fmt(loop_tip_y + head),
    )

    return (
        '<svg class="flow-arrows" viewBox="0 0 {w} {h}" xmlns="{ns}" '
        'aria-hidden="true" focusable="false">'
        '<g class="flow-main">{main}</g>'
        '<path class="diamond-shape" d="{diamond}"/>'
        '<g class="flow-loop">'
        '<path class="flow-loop-line" d="{loop_line}"/>'
        '<path d="{loop_head}"/>'
        "</g>"
        "</svg>"
    ).format(
        w=_fmt(width),
        h=_fmt(height),
        ns=SVG_NS,
        main=main_paths,
        diamond=diamond_path,
        loop_line=loop_line,
        loop_head=loop_head,
    )


# ---------------------------------------------------------------------------
# Generic graph flow layout


def _box_center(box, diamond):
    if diamond is not None:
        return float(diamond["cx"]), float(diamond["cy"])
    return (
        float(box["left"]) + float(box["width"]) / 2.0,
        float(box["top"]) + float(box["height"]) / 2.0,
    )


def _anchor(box, diamond, side):
    if diamond is not None:
        cx, cy, radius = (
            float(diamond["cx"]),
            float(diamond["cy"]),
            float(diamond["radius"]),
        )
        anchors = {
            "left": (cx - radius, cy),
            "right": (cx + radius, cy),
            "top": (cx, cy - radius),
            "bottom": (cx, cy + radius),
        }
    else:
        left, top = float(box["left"]), float(box["top"])
        width, height = float(box["width"]), float(box["height"])
        anchors = {
            "left": (left, top + height / 2.0),
            "right": (left + width, top + height / 2.0),
            "top": (left + width / 2.0, top),
            "bottom": (left + width / 2.0, top + height),
        }
    if side not in anchors:
        raise ValueError("unknown edge side: {!r}".format(side))
    return anchors[side]


def _infer_sides(from_box, from_diamond, to_box, to_diamond):
    fcx, fcy = _box_center(from_box, from_diamond)
    tcx, tcy = _box_center(to_box, to_diamond)
    dx, dy = tcx - fcx, tcy - fcy
    if abs(dx) >= abs(dy):
        return ("right", "left") if dx >= 0 else ("left", "right")
    return ("bottom", "top") if dy >= 0 else ("top", "bottom")


def _head_horizontal(tip_x, y, direction, head):
    base = tip_x - direction * head
    return "M {} {} L {} {} L {} {}".format(
        _fmt(base), _fmt(y - 7), _fmt(tip_x), _fmt(y), _fmt(base), _fmt(y + 7)
    )


def _head_vertical(x, tip_y, direction, head):
    base = tip_y - direction * head
    return "M {} {} L {} {} L {} {}".format(
        _fmt(x - 7), _fmt(base), _fmt(x), _fmt(tip_y), _fmt(x + 7), _fmt(base)
    )


def _edge_path(edge, boxes, diamonds, head):
    source = edge["from"]
    target = edge["to"]
    from_box = boxes.get(source)
    to_box = boxes.get(target)
    from_diamond = diamonds.get(source)
    to_diamond = diamonds.get(target)
    if (from_box is None and from_diamond is None) or (
        to_box is None and to_diamond is None
    ):
        raise ValueError(
            "edge {!r} -> {!r} references an unknown slot".format(source, target)
        )

    if edge.get("route") == "below":
        start = _anchor(from_box, from_diamond, "bottom")
        end = _anchor(to_box, to_diamond, "bottom")
        offset = float(edge.get("offset", 0))
        y = max(start[1], end[1]) + offset
        base_y = end[1] + head
        line = "M {} {} V {} H {} V {}".format(
            _fmt(start[0]), _fmt(start[1]), _fmt(y), _fmt(end[0]), _fmt(base_y)
        )
        return line, _head_vertical(end[0], end[1], -1, head)

    auto_from, auto_to = _infer_sides(from_box, from_diamond, to_box, to_diamond)
    from_side = edge.get("from_side", auto_from)
    to_side = edge.get("to_side", auto_to)
    sx, sy = _anchor(from_box, from_diamond, from_side)
    ex, ey = _anchor(to_box, to_diamond, to_side)
    from_h = from_side in ("left", "right")
    to_h = to_side in ("left", "right")

    if from_h and to_h:
        direction = 1 if to_side == "left" else -1
        base_x = ex - direction * head
        if abs(sy - ey) < 0.01:
            line = "M {} {} H {}".format(_fmt(sx), _fmt(sy), _fmt(base_x))
        else:
            mid_x = (sx + ex) / 2.0
            line = "M {} {} H {} V {} H {}".format(
                _fmt(sx), _fmt(sy), _fmt(mid_x), _fmt(ey), _fmt(base_x)
            )
        return line, _head_horizontal(ex, ey, direction, head)

    if not from_h and not to_h:
        direction = 1 if to_side == "top" else -1
        base_y = ey - direction * head
        if abs(sx - ex) < 0.01:
            line = "M {} {} V {}".format(_fmt(sx), _fmt(sy), _fmt(base_y))
        else:
            mid_y = (sy + ey) / 2.0
            line = "M {} {} V {} H {} V {}".format(
                _fmt(sx), _fmt(sy), _fmt(mid_y), _fmt(ex), _fmt(base_y)
            )
        return line, _head_vertical(ex, ey, direction, head)

    if from_h and not to_h:
        direction = 1 if to_side == "top" else -1
        base_y = ey - direction * head
        line = "M {} {} H {} V {}".format(_fmt(sx), _fmt(sy), _fmt(ex), _fmt(base_y))
        return line, _head_vertical(ex, ey, direction, head)

    direction = 1 if to_side == "left" else -1
    base_x = ex - direction * head
    line = "M {} {} V {} H {}".format(_fmt(sx), _fmt(sy), _fmt(ey), _fmt(base_x))
    return line, _head_horizontal(ex, ey, direction, head)


def graph_layer(layout):
    """Build connectors and decision diamonds for a declarative graph layout."""
    width = layout["width"]
    height = layout["height"]
    head = layout.get("arrow_head", 8)
    boxes = layout["nodes"]
    diamonds = layout.get("diamonds", {})
    edges = layout.get("edges", [])

    main_parts = []
    loop_parts = []
    for edge in edges:
        line, tip = _edge_path(edge, boxes, diamonds, head)
        if edge.get("style") == "loop":
            if edge.get("dashed", True):
                loop_parts.append('<path class="flow-loop-line" d="{}"/>'.format(line))
            else:
                loop_parts.append('<path d="{}"/>'.format(line))
            if edge.get("arrow", True):
                loop_parts.append('<path d="{}"/>'.format(tip))
        else:
            main_parts.append('<path d="{}"/>'.format(line))
            if edge.get("arrow", True):
                main_parts.append('<path d="{}"/>'.format(tip))

    diamond_paths = []
    for slot, diamond in diamonds.items():
        cx, cy, radius = diamond["cx"], diamond["cy"], diamond["radius"]
        path = "M {cx} {top} L {right} {cy} L {cx} {bottom} L {left} {cy} Z".format(
            cx=_fmt(cx),
            top=_fmt(cy - radius),
            right=_fmt(cx + radius),
            cy=_fmt(cy),
            bottom=_fmt(cy + radius),
            left=_fmt(cx - radius),
        )
        diamond_paths.append('<path class="diamond-shape" d="{}"/>'.format(path))

    return (
        '<svg class="flow-arrows" viewBox="0 0 {w} {h}" xmlns="{ns}" '
        'aria-hidden="true" focusable="false">'
        '<g class="flow-main">{main}</g>'
        "{diamonds}"
        '<g class="flow-loop">{loop}</g>'
        "</svg>"
    ).format(
        w=_fmt(width),
        h=_fmt(height),
        ns=SVG_NS,
        main="".join(main_parts),
        diamonds="".join(diamond_paths),
        loop="".join(loop_parts),
    )


def lane_return_layer():
    """Dashed return arrow from the last swimlane back to the first."""
    width = tokens.CONTENT_WIDTH
    lane_width = tokens.LANE_WIDTH
    height = 64
    mid = height / 2.0
    head = 10
    x_left = lane_width / 2.0
    x_right = width - lane_width / 2.0
    line = "M {} 0 V {} H {} V {}".format(
        _fmt(x_right), _fmt(mid), _fmt(x_left), _fmt(head)
    )
    tip = "M {} {} L {} 0 L {} {}".format(
        _fmt(x_left - 7), _fmt(head), _fmt(x_left), _fmt(x_left + 7), _fmt(head)
    )
    return (
        '<svg class="lane-return-arrows" viewBox="0 0 {w} {h}" xmlns="{ns}" '
        'aria-hidden="true" focusable="false">'
        '<g class="flow-loop">'
        '<path class="flow-loop-line" d="{line}"/>'
        '<path d="{tip}"/>'
        "</g>"
        "</svg>"
    ).format(
        w=_fmt(width),
        h=_fmt(height),
        ns=SVG_NS,
        line=line,
        tip=tip,
    )
