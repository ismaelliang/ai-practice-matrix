"""Inline SVG builders. All colour and stroke styling lives in style.css."""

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
