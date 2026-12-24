"""Deterministic HTML rendering for diagram specs."""

import html
import importlib
import importlib.util
import re
import sys
from pathlib import Path

from . import components, tokens

REPO_ROOT = Path(__file__).resolve().parent.parent
STYLE_PATH = Path(__file__).with_name("style.css")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
REQUIRED_KEYS = (
    "slug",
    "header",
    "problem_method",
    "flow",
    "quotes",
    "limits",
    "footer",
)
SECTION_REQUIRED_KEYS = ("slug", "header", "sections", "footer")


def style_css():
    return STYLE_PATH.read_text(encoding="utf-8")


def _validate_flow_layout(layout, label):
    if layout["width"] != tokens.CONTENT_WIDTH:
        raise ValueError(
            "{} layout width must equal content width {}px".format(
                label, tokens.CONTENT_WIDTH
            )
        )
    for slot, box in layout["nodes"].items():
        if box["left"] < 0 or box["top"] < 0:
            raise ValueError(
                "node {!r} starts outside the {} canvas".format(slot, label)
            )
        if box["left"] + box["width"] > layout["width"]:
            raise ValueError(
                "node {!r} overflows the {} canvas".format(slot, label)
            )
        if box["top"] + box["height"] > layout["height"]:
            raise ValueError(
                "node {!r} overflows the {} canvas".format(slot, label)
            )
    for slot, diamond in layout.get("diamonds", {}).items():
        radius = diamond["radius"]
        if diamond["cx"] - radius < 0 or diamond["cx"] + radius > layout["width"]:
            raise ValueError("diamond {!r} overflows the flow canvas".format(slot))
        if diamond["cy"] - radius < 0 or diamond["cy"] + radius > layout["height"]:
            raise ValueError("diamond {!r} overflows the flow canvas".format(slot))
    raw_labels = layout.get("labels", [])
    label_items = raw_labels.values() if isinstance(raw_labels, dict) else raw_labels
    for label_item in label_items:
        if not (0 <= label_item["left"] <= layout["width"]):
            raise ValueError("flow label starts outside the flow canvas")
        if not (0 <= label_item["top"] <= layout["height"]):
            raise ValueError("flow label starts outside the flow canvas")


def _validate_block(block):
    from . import components

    if not isinstance(block, dict):
        raise ValueError("section block must be a dict")
    kind = block.get("kind")
    if kind not in components.BLOCK_KINDS:
        raise ValueError("unknown block kind: {!r}".format(kind))
    if kind in ("graph", "flow"):
        _validate_flow_layout(block["layout"], kind)
    if kind == "graph":
        names = {node["slot"] for node in block["nodes"]}
        layout_nodes = set(block["layout"]["nodes"])
        layout_diamonds = set(block["layout"].get("diamonds", {}))
        decisions = {
            node["slot"] for node in block["nodes"] if node["kind"] == "decision"
        }
        if layout_diamonds != decisions:
            raise ValueError("graph diamonds must match decision node slots")
        if layout_nodes != names - decisions:
            raise ValueError("graph node boxes must match non-decision slots")
        for edge in block["layout"].get("edges", []):
            for side in ("from", "to"):
                slot = edge.get(side)
                if slot not in names:
                    raise ValueError(
                        "graph edge references unknown slot: {!r}".format(slot)
                    )
    if kind == "pipeline":
        if len(block["nodes"]) < 2:
            raise ValueError("pipeline needs at least two nodes")
        arrows = block.get("arrows", [])
        if arrows and len(arrows) != len(block["nodes"]) - 1:
            raise ValueError("pipeline arrows must match node gaps")
    if kind == "card_grid":
        if int(block.get("columns", 2)) not in (2, 3, 4):
            raise ValueError("card_grid columns must be 2, 3 or 4")
        if not block.get("cards"):
            raise ValueError("card_grid needs cards")
    if kind == "compare":
        if len(block.get("columns", [])) != 2:
            raise ValueError("compare needs exactly two columns")
    if kind == "swimlanes":
        if len(block.get("lanes", [])) != tokens.LANE_COUNT:
            raise ValueError(
                "swimlanes needs exactly {} lanes".format(tokens.LANE_COUNT)
            )
    if kind == "timeline":
        if not block.get("steps"):
            raise ValueError("timeline needs at least one step")
    if kind == "panel":
        if int(block.get("columns", 1)) not in (1, 2):
            raise ValueError("panel columns must be 1 or 2")
        if not block.get("items"):
            raise ValueError("panel needs items")
    if kind == "callouts":
        if int(block.get("columns", 1)) not in (1, 2):
            raise ValueError("callouts columns must be 1 or 2")
        if not block.get("items"):
            raise ValueError("callouts needs items")
    if kind in ("quotes", "limits"):
        if kind == "quotes" and not block.get("items"):
            raise ValueError("quotes needs items")
        if kind == "limits" and (
            "conditions" not in block or "failures" not in block
        ):
            raise ValueError("limits needs conditions and failures")


def validate_spec(spec):
    if not isinstance(spec, dict):
        raise ValueError("spec must be a dict")
    if "sections" in spec:
        missing = [key for key in SECTION_REQUIRED_KEYS if key not in spec]
        if missing:
            raise ValueError("spec is missing keys: {}".format(", ".join(missing)))
        slug = spec["slug"]
        if not isinstance(slug, str) or not SLUG_RE.match(slug):
            raise ValueError("invalid slug: {!r}".format(slug))
        if not isinstance(spec["sections"], list) or not spec["sections"]:
            raise ValueError("sections must be a non-empty list")
        for block in spec["sections"]:
            _validate_block(block)
    else:
        missing = [key for key in REQUIRED_KEYS if key not in spec]
        if missing:
            raise ValueError("spec is missing keys: {}".format(", ".join(missing)))
        slug = spec["slug"]
        if not isinstance(slug, str) or not SLUG_RE.match(slug):
            raise ValueError("invalid slug: {!r}".format(slug))
        _validate_flow_layout(spec["flow"]["layout"], "flow")
    if spec["footer"]["right"].lower() != "generated by diagram_kit":
        raise ValueError("footer right label must say generated by diagram_kit")


def load_spec(target):
    """Load a spec from a module name (diagram_specs.x) or a .py file path."""
    target = str(target)
    path = Path(target)
    if not path.exists() and not path.suffix:
        candidate = Path(target + ".py")
        if candidate.exists():
            path = candidate
    if path.suffix == ".py" or path.exists():
        if not path.is_file():
            raise FileNotFoundError("spec file not found: {}".format(target))
        module_name = "diagram_spec_{}".format(path.stem)
        spec_from_file = importlib.util.spec_from_file_location(
            module_name, str(path.resolve())
        )
        if spec_from_file is None or spec_from_file.loader is None:
            raise ImportError("cannot load spec file: {}".format(target))
        module = importlib.util.module_from_spec(spec_from_file)
        spec_from_file.loader.exec_module(module)
    else:
        repo_root = str(REPO_ROOT)
        if repo_root not in sys.path:
            sys.path.insert(0, repo_root)
        try:
            module = importlib.import_module(target)
        except ModuleNotFoundError:
            dotted_file = Path(target.replace(".", "/") + ".py")
            if not dotted_file.is_file():
                raise
            spec_from_file = importlib.util.spec_from_file_location(
                "diagram_spec_{}".format(dotted_file.stem), str(dotted_file.resolve())
            )
            module = importlib.util.module_from_spec(spec_from_file)
            spec_from_file.loader.exec_module(module)
    spec = getattr(module, "SPEC", None)
    if spec is None:
        raise ValueError("spec module must define SPEC")
    validate_spec(spec)
    return spec


def render_html(spec):
    validate_spec(spec)
    title = spec.get("document_title") or "{} · AI 实践矩阵".format(spec["slug"])
    body = components.compose_sheet(spec)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="zh-CN">\n'
        "<head>\n"
        '<meta charset="utf-8" />\n'
        "<title>{title}</title>\n"
        '<link rel="preconnect" href="https://fonts.googleapis.com" />\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
        '<link rel="stylesheet" href="{fonts}" />\n'
        "<style>\n{vars}\n{css}\n</style>\n"
        "</head>\n"
        "<body>\n"
        "{body}\n"
        "</body>\n"
        "</html>\n"
    ).format(
        title=html.escape(title),
        fonts=tokens.GOOGLE_FONTS_URL,
        vars=tokens.css_variables(),
        css=style_css(),
        body=body,
    )
