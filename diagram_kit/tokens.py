"""Design tokens for diagram_kit: the single source of truth.

Every colour, type size, spacing step, radius, stroke width, icon size and
canvas measurement used by the generated diagrams is defined here. Components
and style.css reference these tokens through the CSS custom properties emitted
by :func:`css_variables`; nothing else may hardcode a raw colour.
"""

from collections import OrderedDict

# Misty-blue monochrome palette: cool page background, charcoal ink, misty-blue
# accent. No warm cream or orange.
PALETTE = OrderedDict(
    [
        ("bg", "#E9F1F7"),
        ("paper", "#FBFDFF"),
        ("ink", "#22282D"),
        ("ink-soft", "#43505B"),
        ("muted", "#667682"),
        ("line", "#C4D5E1"),
        ("line-soft", "#DCE7F0"),
        ("accent", "#5B84A6"),
        ("accent-strong", "#3F6A8F"),
        ("accent-soft", "#D7E7F2"),
        ("accent-tint", "#F3F8FC"),
        ("accent-line", "#B8CEDF"),
        ("mix-secondary", "#8FA9BE"),
        ("mix-neutral", "#C3D2DD"),
    ]
)

FONTS = {
    "sans": (
        "'DM Sans', 'Noto Sans SC', 'Noto Sans CJK SC', "
        "'Helvetica Neue', Helvetica, Arial, sans-serif"
    ),
}
FONT_STACK = [
    "DM Sans",
    "Noto Sans SC",
    "Noto Sans CJK SC",
    "Helvetica Neue",
    "Helvetica",
    "Arial",
    "sans-serif",
]
GOOGLE_FONTS_URL = (
    "https://fonts.googleapis.com/css2?"
    "family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,600;9..40,700"
    "&family=Noto+Sans+SC:wght@400;500;600;700&display=swap"
)

FONT_SIZES = (11, 12, 13, 14, 15, 16, 18, 20, 24, 28, 32, 48)
FONT_WEIGHTS = (400, 500, 600, 700)

SPACING = (4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 80)
RADII = OrderedDict(
    [
        ("8", 8),
        ("12", 12),
        ("16", 16),
        ("20", 20),
        ("pill", 999),
    ]
)
STROKES = OrderedDict(
    [
        ("hairline", 1),
        ("outline", 1.5),
        ("emphasis", 2),
    ]
)
ICON_SIZES = (16, 20, 24, 28)
CANVAS = {
    "width": 1600,
    "pad_y": 64,
    "pad_x": 80,
}
CONTENT_WIDTH = CANVAS["width"] - 2 * CANVAS["pad_x"]
LANE_GAP = 72
LANE_WIDTH = (CONTENT_WIDTH - 2 * LANE_GAP) // 3
LANE_COUNT = 3

FONT_SIZE_VALUES = set(FONT_SIZES)
SPACING_VALUES = set(SPACING)
RADIUS_VALUES = set(RADII.values())
STROKE_VALUES = set(STROKES.values())
ICON_SIZE_VALUES = set(ICON_SIZES)


def hex_to_rgb(value):
    """Convert ``#RRGGBB`` to an ``(r, g, b)`` integer tuple."""
    raw = value.lstrip("#")
    if len(raw) != 6:
        raise ValueError("expected a 6-digit hex colour, got {!r}".format(value))
    return tuple(int(raw[index : index + 2], 16) for index in (0, 2, 4))


PALETTE_RGB = OrderedDict(
    (name, hex_to_rgb(value)) for name, value in PALETTE.items()
)
PALETTE_RGB_TO_NAME = OrderedDict(
    (rgb, name) for name, rgb in PALETTE_RGB.items()
)
RGB_TO_HEX = OrderedDict(
    (rgb, value) for (name, value), rgb in zip(PALETTE.items(), PALETTE_RGB.values())
)


def rgb_string(rgb):
    """Format an ``(r, g, b)`` tuple the way browsers report computed colours."""
    return "rgb({}, {}, {})".format(*rgb)


def css_variables():
    """Return the generated ``:root`` block for all design tokens."""
    lines = [":root {"]
    for name, value in PALETTE.items():
        lines.append("  --color-{}: {};".format(name, value))
    lines.append("  --font-sans: {};".format(FONTS["sans"]))
    for size in FONT_SIZES:
        lines.append("  --text-{}: {}px;".format(size, size))
    for step in SPACING:
        lines.append("  --space-{}: {}px;".format(step, step))
    for name, value in RADII.items():
        lines.append("  --radius-{}: {}px;".format(name, value))
    for name, value in STROKES.items():
        lines.append("  --stroke-{}: {}px;".format(name, value))
    for size in ICON_SIZES:
        lines.append("  --icon-{}: {}px;".format(size, size))
    lines.append("  --canvas-width: {}px;".format(CANVAS["width"]))
    lines.append("  --canvas-pad-y: {}px;".format(CANVAS["pad_y"]))
    lines.append("  --canvas-pad-x: {}px;".format(CANVAS["pad_x"]))
    lines.append("  --content-width: {}px;".format(CONTENT_WIDTH))
    lines.append("  --lane-count: {};".format(LANE_COUNT))
    lines.append("  --lane-width: {}px;".format(LANE_WIDTH))
    lines.append("  --lane-gap: {}px;".format(LANE_GAP))
    lines.append("}")
    return "\n".join(lines)
