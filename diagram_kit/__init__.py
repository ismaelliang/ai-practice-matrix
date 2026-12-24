"""Code-driven diagram generator for ai-practice-matrix.

Pure-stdlib HTML rendering with a strict design token system, plus
Playwright-backed PNG capture and layout/style checks.
"""

from collections import OrderedDict

from .tokens import CANVAS, PALETTE, SPACING

# Explicit mapping of migrated diagram slugs to their diagram_kit spec module.
# A PNG in diagrams/ is sourced either by a matching .excalidraw file or by
# an entry here.
DIAGRAM_KIT_SPECS = OrderedDict(
    [
        ("verify-inside-loop", "diagram_specs.verify_inside_loop"),
    ]
)

__all__ = ["CANVAS", "DIAGRAM_KIT_SPECS", "PALETTE", "SPACING"]
