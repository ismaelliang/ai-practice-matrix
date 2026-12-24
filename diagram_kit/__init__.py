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
        ("matrix-overview", "diagram_specs.matrix_overview"),
        ("verify-inside-loop", "diagram_specs.verify_inside_loop"),
        ("align-goal-before-building", "diagram_specs.align_goal_before_building"),
        ("human-owns-direction", "diagram_specs.human_owns_direction"),
        ("provide-project-context", "diagram_specs.provide_project_context"),
        ("measure-outcomes-not-usage", "diagram_specs.measure_outcomes_not_usage"),
        ("parallelize-after-boundaries", "diagram_specs.parallelize_after_boundaries"),
    ]
)

__all__ = ["CANVAS", "DIAGRAM_KIT_SPECS", "PALETTE", "SPACING"]
