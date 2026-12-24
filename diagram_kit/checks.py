"""Playwright layout and style lint for rendered diagram HTML.

Checks the real rendered page in Chromium: canvas width and padding, overflow,
clipped text, overlapping cards/labels, font stack, and that every computed
colour, radius, border width, stroke width, font size and spacing value stays
inside the design tokens. Prints a JSON report and exits nonzero on failure.
"""

import json
import math
from pathlib import Path

from . import tokens
from .build import playwright_available, run_in_browser_env
from .render import REPO_ROOT, load_spec

CHECK_JS = r"""
(tk) => {
  const palette = tk.paletteRgbToHex;
  const shapeTags = new Set(['path', 'circle', 'line', 'rect', 'polygon', 'polyline', 'ellipse']);
  const spacingProps = [
    ['paddingTop', 'padding-top'], ['paddingRight', 'padding-right'],
    ['paddingBottom', 'padding-bottom'], ['paddingLeft', 'padding-left'],
    ['marginTop', 'margin-top'], ['marginRight', 'margin-right'],
    ['marginBottom', 'margin-bottom'], ['marginLeft', 'margin-left'],
    ['rowGap', 'row-gap'], ['columnGap', 'column-gap']
  ];

  function parseColor(value) {
    if (value === null || value === undefined) return null;
    const s = String(value).trim();
    if (!s || s === 'none' || s === 'transparent') return null;
    const m = s.match(/^rgba?\(([^)]+)\)$/);
    if (!m) return { key: s, raw: s, transparent: false };
    const parts = m[1].split(/[,\s\/]+/).filter(Boolean).map(Number);
    if (parts.length >= 4 && parts[3] === 0) return { transparent: true, key: 'transparent', raw: s };
    if (parts.length < 3 || parts.some(v => !isFinite(v))) return { key: s, raw: s, transparent: false };
    const r = Math.round(parts[0]), g = Math.round(parts[1]), b = Math.round(parts[2]);
    return { key: [r, g, b].join(','), raw: s, transparent: false };
  }

  function normFont(value) {
    return String(value || '').split(',')
      .map(part => part.trim().replace(/^["']|["']$/g, '').trim())
      .filter(Boolean);
  }

  function selectorFor(el) {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    const cls = el.getAttribute && el.getAttribute('class');
    if (cls) s += '.' + cls.trim().split(/\s+/).join('.');
    return s;
  }

  function snippet(el) {
    return String(el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 60);
  }

  function inScale(value, scale) {
    return scale.some(item => Math.abs(item - value) < 0.011);
  }

  function numOut(value) {
    return Math.abs(value - Math.round(value)) < 0.001 ? Math.round(value) : Math.round(value * 100) / 100;
  }

  function record(map, key) {
    map[key] = (map[key] || 0) + 1;
  }

  function newCategory() {
    return { count: 0, items: [] };
  }

  function addViolation(categories, name, entry) {
    const cat = categories[name];
    cat.count += 1;
    if (cat.items.length < 40) cat.items.push(entry);
  }

  const categories = {
    colors: newCategory(),
    borderWidths: newCategory(),
    radii: newCategory(),
    strokeWidths: newCategory(),
    fontSizes: newCategory(),
    spacing: newCategory(),
    fontStacks: newCategory()
  };
  const seen = {
    colors: {},
    borderWidths: {},
    radii: {},
    strokeWidths: {},
    fontSizes: {},
    spacing: {}
  };

  const body = document.body;
  const sheet = document.querySelector('.sheet');
  const sheetRect = sheet.getBoundingClientRect();
  const sheetStyle = getComputedStyle(sheet);

  const elements = Array.from(document.querySelectorAll('body, body *'));
  for (const el of elements) {
    const tag = el.tagName.toLowerCase();
    const cs = getComputedStyle(el);
    const selector = selectorFor(el);

    const fontSize = parseFloat(cs.fontSize);
    if (!isFinite(fontSize) || !inScale(fontSize, tk.fontSizes)) {
      addViolation(categories, 'fontSizes', {
        selector: selector, property: 'font-size', value: cs.fontSize
      });
    } else {
      record(seen.fontSizes, numOut(fontSize));
    }

    const stack = normFont(cs.fontFamily);
    if (JSON.stringify(stack) !== JSON.stringify(tk.fontStack)) {
      addViolation(categories, 'fontStacks', {
        selector: selector, property: 'font-family', value: stack.join(', ')
      });
    }

    const color = parseColor(cs.color);
    if (color && !color.transparent) {
      if (!(color.key in palette)) {
        addViolation(categories, 'colors', {
          selector: selector, property: 'color', value: cs.color
        });
      } else {
        record(seen.colors, palette[color.key]);
      }
    }

    const bg = parseColor(cs.backgroundColor);
    if (bg && !bg.transparent) {
      if (!(bg.key in palette)) {
        addViolation(categories, 'colors', {
          selector: selector, property: 'background-color', value: cs.backgroundColor
        });
      } else {
        record(seen.colors, palette[bg.key]);
      }
    }

    for (const side of ['Top', 'Right', 'Bottom', 'Left']) {
      const widthRaw = cs['border' + side + 'Width'];
      const style = cs['border' + side + 'Style'];
      const width = parseFloat(widthRaw);
      if (width > 0 && style !== 'none' && style !== 'hidden') {
        if (!inScale(width, tk.strokeWidths)) {
          addViolation(categories, 'borderWidths', {
            selector: selector,
            property: 'border-' + side.toLowerCase() + '-width',
            value: widthRaw
          });
        } else {
          record(seen.borderWidths, numOut(width));
        }
        const borderColorRaw = cs['border' + side + 'Color'];
        const borderColor = parseColor(borderColorRaw);
        if (borderColor && !borderColor.transparent) {
          if (!(borderColor.key in palette)) {
            addViolation(categories, 'colors', {
              selector: selector,
              property: 'border-' + side.toLowerCase() + '-color',
              value: borderColorRaw
            });
          } else {
            record(seen.colors, palette[borderColor.key]);
          }
        }
      }
    }

    const radiusValues = [
      cs.borderTopLeftRadius, cs.borderTopRightRadius,
      cs.borderBottomRightRadius, cs.borderBottomLeftRadius
    ];
    for (const radiusRaw of radiusValues) {
      const radius = parseFloat(radiusRaw);
      if (!isFinite(radius)) continue;
      if (radius > 0 && !inScale(radius, tk.radii)) {
        addViolation(categories, 'radii', {
          selector: selector, property: 'border-radius', value: radiusRaw
        });
      } else if (radius > 0) {
        record(seen.radii, numOut(radius));
      }
    }

    for (const [prop, cssName] of spacingProps) {
      const raw = cs[prop];
      if (!raw || raw === 'normal' || raw === 'auto') continue;
      const value = parseFloat(raw);
      if (!isFinite(value)) continue;
      if (value > 0 && !inScale(value, tk.spacing)) {
        addViolation(categories, 'spacing', {
          selector: selector, property: cssName, value: raw
        });
      } else if (value > 0) {
        record(seen.spacing, numOut(value));
      }
    }

    if (shapeTags.has(tag)) {
      const strokeRaw = cs.stroke;
      const stroke = parseColor(strokeRaw);
      if (stroke && !stroke.transparent) {
        if (!(stroke.key in palette)) {
          addViolation(categories, 'colors', {
            selector: selector, property: 'stroke', value: strokeRaw
          });
        } else {
          record(seen.colors, palette[stroke.key]);
        }
        const strokeWidthRaw = cs.strokeWidth;
        const strokeWidth = parseFloat(strokeWidthRaw);
        if (!inScale(strokeWidth, tk.strokeWidths)) {
          addViolation(categories, 'strokeWidths', {
            selector: selector, property: 'stroke-width', value: strokeWidthRaw
          });
        } else {
          record(seen.strokeWidths, numOut(strokeWidth));
        }
      }
      const fillRaw = cs.fill;
      const fill = parseColor(fillRaw);
      if (fill && !fill.transparent) {
        if (!(fill.key in palette)) {
          addViolation(categories, 'colors', {
            selector: selector, property: 'fill', value: fillRaw
          });
        } else {
          record(seen.colors, palette[fill.key]);
        }
      }
    }
  }

  // Clipped text: text boxes must not overflow their own scroll area.
  const clipped = [];
  let textBoxesChecked = 0;
  for (const el of Array.from(document.querySelectorAll('body *'))) {
    if (el.closest('svg')) continue;
    const ownText = Array.from(el.childNodes)
      .filter(node => node.nodeType === 3)
      .map(node => node.textContent)
      .join('')
      .trim();
    if (!ownText) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (el.clientWidth <= 0 || el.clientHeight <= 0) continue;
    textBoxesChecked += 1;
    if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) {
      clipped.push({
        selector: selectorFor(el),
        text: snippet(el),
        clientWidth: el.clientWidth,
        scrollWidth: el.scrollWidth,
        clientHeight: el.clientHeight,
        scrollHeight: el.scrollHeight
      });
    }
  }

  // Every visible text run must sit inside the sheet content box.
  const padTop = parseFloat(sheetStyle.paddingTop);
  const padRight = parseFloat(sheetStyle.paddingRight);
  const padBottom = parseFloat(sheetStyle.paddingBottom);
  const padLeft = parseFloat(sheetStyle.paddingLeft);
  const contentBox = {
    left: sheetRect.left + padLeft,
    top: sheetRect.top + padTop,
    right: sheetRect.right - padRight,
    bottom: sheetRect.bottom - padBottom
  };
  const textOutOfBounds = [];
  const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    const text = (node.textContent || '').trim();
    if (!text) continue;
    const parent = node.parentElement;
    if (!parent || parent.closest('svg')) continue;
    if (parent.tagName === 'SCRIPT' || parent.tagName === 'STYLE') continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    const rects = Array.from(range.getClientRects()).filter(r => r.width > 0.5 && r.height > 0.5);
    for (const r of rects) {
      if (
        r.left < contentBox.left - 1 ||
        r.right > contentBox.right + 1 ||
        r.top < contentBox.top - 1 ||
        r.bottom > contentBox.bottom + 1
      ) {
        if (textOutOfBounds.length < 40) {
          textOutOfBounds.push({
            selector: selectorFor(parent),
            text: text.replace(/\s+/g, ' ').slice(0, 60),
            rect: { left: Math.round(r.left), top: Math.round(r.top), right: Math.round(r.right), bottom: Math.round(r.bottom) }
          });
        }
      }
    }
  }

  function rectOf(el) {
    const r = el.getBoundingClientRect();
    return {
      left: r.left, top: r.top, right: r.right, bottom: r.bottom,
      width: r.width, height: r.height
    };
  }

  function overlapArea(a, b) {
    const x = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
    const y = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
    return x * y;
  }

  const overlaps = [];
  const majorEls = Array.from(document.querySelectorAll(
    '.flow-node, .diamond-shape, .quote, .limit-col, .legend, .flow-note .pill, ' +
    '.pipeline-node, .info-card, .compare-col, .lane, .tl-step, .panel, .callout'
  ));
  const majorRects = majorEls.map(el => ({ el: el, rect: rectOf(el), selector: selectorFor(el) }));
  for (let i = 0; i < majorRects.length; i += 1) {
    for (let j = i + 1; j < majorRects.length; j += 1) {
      const area = overlapArea(majorRects[i].rect, majorRects[j].rect);
      if (area > 0.25) {
        overlaps.push({
          a: majorRects[i].selector,
          b: majorRects[j].selector,
          area: Math.round(area * 100) / 100
        });
      }
    }
  }

  // Container overflow and bounds for the major cards/panels of every layout.
  const contentOverflow = [];
  const contentBounds = [];
  for (const el of majorEls) {
    if (el.closest('svg')) continue;
    const selector = selectorFor(el);
    if (!el.classList.contains('flow-node')) {
      if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) {
        contentOverflow.push({
          selector: selector,
          text: snippet(el),
          clientWidth: el.clientWidth,
          scrollWidth: el.scrollWidth,
          clientHeight: el.clientHeight,
          scrollHeight: el.scrollHeight
        });
      }
    }
    const r = rectOf(el);
    if (
      r.left < contentBox.left - 1 ||
      r.right > contentBox.right + 1 ||
      r.top < contentBox.top - 1 ||
      r.bottom > contentBox.bottom + 1
    ) {
      contentBounds.push({
        selector: selector,
        text: snippet(el),
        rect: {
          left: Math.round(r.left), top: Math.round(r.top),
          right: Math.round(r.right), bottom: Math.round(r.bottom)
        }
      });
    }
  }

  const labelOverlaps = [];
  const flowNodes = Array.from(document.querySelectorAll('.flow-node'));
  const flowLabels = Array.from(document.querySelectorAll('.flow-label, .diamond-label'));
  for (const label of flowLabels) {
    const lr = rectOf(label);
    for (const node of flowNodes) {
      const area = overlapArea(lr, rectOf(node));
      if (area > 0.25) {
        labelOverlaps.push({
          label: selectorFor(label),
          text: snippet(label),
          node: selectorFor(node),
          area: Math.round(area * 100) / 100
        });
      }
    }
  }

  const cleanSeen = {};
  for (const key of Object.keys(seen)) {
    cleanSeen[key] = Object.keys(seen[key]).sort((a, b) => {
      const na = parseFloat(a), nb = parseFloat(b);
      if (!isNaN(na) && !isNaN(nb)) return na - nb;
      return a < b ? -1 : a > b ? 1 : 0;
    });
  }

  return {
    viewport: { width: window.innerWidth, height: window.innerHeight },
    scroll: {
      docWidth: document.documentElement.scrollWidth,
      docHeight: document.documentElement.scrollHeight,
      bodyWidth: document.body.scrollWidth,
      bodyHeight: document.body.scrollHeight
    },
    sheet: {
      width: sheetRect.width,
      height: sheetRect.height,
      padding: { top: padTop, right: padRight, bottom: padBottom, left: padLeft }
    },
    bodyFontStack: normFont(getComputedStyle(body).fontFamily),
    counts: {
      elements: elements.length,
      shapes: Array.from(document.querySelectorAll('path, circle, line, rect, polygon, polyline, ellipse')).length,
      textBoxes: textBoxesChecked
    },
    violations: categories,
    seen: cleanSeen,
    clipped: clipped,
    textOutOfBounds: textOutOfBounds,
    overlaps: overlaps,
    labelOverlaps: labelOverlaps,
    contentOverflow: contentOverflow,
    contentBounds: contentBounds
  };
}
"""


def resolve_target(target):
    """Resolve an HTML path or a spec target to a built HTML file path."""
    target = str(target)
    path = Path(target)
    if path.suffix == ".html" or (path.is_file() and path.suffix != ".py"):
        return path.resolve()
    spec = load_spec(target)
    html_path = REPO_ROOT / "dist" / "diagrams" / "{}.html".format(spec["slug"])
    if not html_path.is_file():
        raise FileNotFoundError(
            "built HTML not found at {}; run python3 -m diagram_kit build {}".format(
                html_path, target
            )
        )
    return html_path


def check_html(html_path):
    """Run the Playwright layout/style checks and return the report dict."""
    from playwright.sync_api import sync_playwright

    html_path = Path(html_path).resolve()
    palette_map = OrderedPaletteMap()
    payload = {
        "paletteRgbToHex": palette_map,
        "fontStack": tokens.FONT_STACK,
        "fontSizes": list(tokens.FONT_SIZES),
        "radii": sorted(tokens.RADIUS_VALUES),
        "strokeWidths": sorted(tokens.STROKE_VALUES),
        "spacing": list(tokens.SPACING),
        "canvas": tokens.CANVAS,
    }
    with sync_playwright() as runner:
        browser = runner.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport={"width": tokens.CANVAS["width"], "height": 1000},
                device_scale_factor=1,
            )
            page.goto(html_path.as_uri(), wait_until="networkidle")
            page.evaluate("document.fonts.ready.then(() => true)")
            page.wait_for_timeout(250)
            data = page.evaluate(CHECK_JS, payload)
        finally:
            browser.close()
    return _evaluate_report(html_path, data)


class OrderedPaletteMap(dict):
    """rgb key -> hex string, preserving token order."""

    def __init__(self):
        super(OrderedPaletteMap, self).__init__()
        for rgb, value in tokens.RGB_TO_HEX.items():
            self[",".join(str(channel) for channel in rgb)] = value


def _evaluate_report(html_path, data):
    sheet = data["sheet"]
    scroll = data["scroll"]
    viewport = data["viewport"]
    violations = data["violations"]
    canvas = tokens.CANVAS
    failures = []

    def check(name, ok, detail):
        entry = {"ok": bool(ok)}
        entry.update(detail)
        if not ok:
            failures.append(name)
        return entry

    sheet_width = sheet["width"]
    canvas_ok = (
        abs(sheet_width - canvas["width"]) < 0.01
        and scroll["docWidth"] == canvas["width"]
        and viewport["width"] == canvas["width"]
    )
    checks = {
        "canvas_width": check(
            "canvas_width",
            canvas_ok,
            {
                "expected": canvas["width"],
                "sheet_width": sheet_width,
                "document_width": scroll["docWidth"],
                "viewport_width": viewport["width"],
            },
        ),
        "horizontal_overflow": check(
            "horizontal_overflow",
            scroll["docWidth"] <= viewport["width"]
            and scroll["bodyWidth"] <= viewport["width"],
            {
                "document_scroll_width": scroll["docWidth"],
                "body_scroll_width": scroll["bodyWidth"],
                "viewport_width": viewport["width"],
            },
        ),
        "outer_padding": check(
            "outer_padding",
            sheet["padding"]["top"] == canvas["pad_y"]
            and sheet["padding"]["bottom"] == canvas["pad_y"]
            and sheet["padding"]["left"] == canvas["pad_x"]
            and sheet["padding"]["right"] == canvas["pad_x"],
            {
                "expected": {
                    "top": canvas["pad_y"],
                    "right": canvas["pad_x"],
                    "bottom": canvas["pad_y"],
                    "left": canvas["pad_x"],
                },
                "actual": sheet["padding"],
            },
        ),
        "body_font_stack": check(
            "body_font_stack",
            data["bodyFontStack"] == tokens.FONT_STACK,
            {"expected": tokens.FONT_STACK, "actual": data["bodyFontStack"]},
        ),
        "font_stacks": check(
            "font_stacks",
            violations["fontStacks"]["count"] == 0,
            {
                "count": violations["fontStacks"]["count"],
                "violations": violations["fontStacks"]["items"],
            },
        ),
        "palette": check(
            "palette",
            violations["colors"]["count"] == 0,
            {
                "count": violations["colors"]["count"],
                "violations": violations["colors"]["items"],
                "colors_seen": data["seen"]["colors"],
            },
        ),
        "radii": check(
            "radii",
            violations["radii"]["count"] == 0,
            {
                "allowed": sorted(tokens.RADIUS_VALUES),
                "count": violations["radii"]["count"],
                "violations": violations["radii"]["items"],
                "values_seen": data["seen"]["radii"],
            },
        ),
        "border_widths": check(
            "border_widths",
            violations["borderWidths"]["count"] == 0,
            {
                "allowed": sorted(tokens.STROKE_VALUES),
                "count": violations["borderWidths"]["count"],
                "violations": violations["borderWidths"]["items"],
                "values_seen": data["seen"]["borderWidths"],
            },
        ),
        "stroke_widths": check(
            "stroke_widths",
            violations["strokeWidths"]["count"] == 0,
            {
                "allowed": sorted(tokens.STROKE_VALUES),
                "count": violations["strokeWidths"]["count"],
                "violations": violations["strokeWidths"]["items"],
                "values_seen": data["seen"]["strokeWidths"],
            },
        ),
        "font_sizes": check(
            "font_sizes",
            violations["fontSizes"]["count"] == 0,
            {
                "allowed": list(tokens.FONT_SIZES),
                "count": violations["fontSizes"]["count"],
                "violations": violations["fontSizes"]["items"],
                "values_seen": data["seen"]["fontSizes"],
            },
        ),
        "spacing": check(
            "spacing",
            violations["spacing"]["count"] == 0,
            {
                "allowed": list(tokens.SPACING),
                "count": violations["spacing"]["count"],
                "violations": violations["spacing"]["items"],
                "values_seen": data["seen"]["spacing"],
            },
        ),
        "clipped_text": check(
            "clipped_text",
            len(data["clipped"]) == 0,
            {"checked": data["counts"]["textBoxes"], "failures": data["clipped"]},
        ),
        "text_bounds": check(
            "text_bounds",
            len(data["textOutOfBounds"]) == 0,
            {"failures": data["textOutOfBounds"]},
        ),
        "overlap": check(
            "overlap",
            len(data["overlaps"]) == 0,
            {"failures": data["overlaps"]},
        ),
        "label_overlap": check(
            "label_overlap",
            len(data["labelOverlaps"]) == 0,
            {"failures": data["labelOverlaps"]},
        ),
        "content_overflow": check(
            "content_overflow",
            len(data["contentOverflow"]) == 0,
            {"failures": data["contentOverflow"]},
        ),
        "content_bounds": check(
            "content_bounds",
            len(data["contentBounds"]) == 0,
            {"failures": data["contentBounds"]},
        ),
    }
    canvas_height = scroll["docHeight"]
    if sheet["height"] < canvas_height:
        # The page never scrolls shorter than the viewport; report the sheet's
        # own height so short compact sheets match their content-height PNG.
        canvas_height = int(math.ceil(sheet["height"]))
    metrics = {
        "canvas": {
            "width": scroll["docWidth"],
            "height": canvas_height,
            "viewport_width": viewport["width"],
        },
        "elements": data["counts"]["elements"],
        "svg_shapes": data["counts"]["shapes"],
        "text_boxes_checked": data["counts"]["textBoxes"],
        "content_box": {
            "left": round(sheet["padding"]["left"], 2),
            "right": round(canvas["width"] - sheet["padding"]["right"], 2),
            "top": round(sheet["padding"]["top"], 2),
            "bottom": round(sheet["height"] - sheet["padding"]["bottom"], 2),
        },
    }
    try:
        display_html = str(html_path.relative_to(REPO_ROOT))
    except ValueError:
        display_html = str(html_path)
    return {
        "ok": len(failures) == 0,
        "html": display_html,
        "checks": checks,
        "failures": failures,
        "metrics": metrics,
    }


def cli_check(html_path):
    html_path = Path(html_path).resolve()
    if not html_path.is_file():
        report = {"ok": False, "error": "HTML not found: {}".format(html_path)}
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1
    if not playwright_available():
        return run_in_browser_env(["_check", str(html_path)])
    report = check_html(html_path)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


def main(argv=None):
    import sys

    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: python3 -m diagram_kit check <html-or-spec>", file=sys.stderr)
        return 2
    try:
        target = resolve_target(args[0])
    except Exception as error:
        print(str(error), file=sys.stderr)
        return 2
    return cli_check(target)


if __name__ == "__main__":
    import sys

    sys.exit(main())
