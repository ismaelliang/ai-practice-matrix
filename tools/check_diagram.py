#!/usr/bin/env python3
"""Lint a diagram_kit HTML output (or built spec) with Playwright.

Usage:
  python3 tools/check_diagram.py dist/diagrams/verify-inside-loop.html
  python3 tools/check_diagram.py diagram_specs.verify_inside_loop

Prints a JSON report and exits nonzero when any check fails. When the current
interpreter lacks Playwright, it re-runs under the configured browser python.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from diagram_kit import checks  # noqa: E402


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: python3 tools/check_diagram.py <html-or-spec>", file=sys.stderr)
        return 2
    try:
        target = checks.resolve_target(args[0])
    except Exception as error:
        print(str(error), file=sys.stderr)
        return 2
    return checks.cli_check(target)


if __name__ == "__main__":
    sys.exit(main())
