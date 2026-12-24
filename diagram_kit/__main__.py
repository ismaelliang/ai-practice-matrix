"""CLI: python3 -m diagram_kit build|check <spec-or-html>."""

import argparse
import json
import sys

from . import build as build_mod
from . import checks
from .render import load_spec


def _build_parser():
    parser = argparse.ArgumentParser(
        prog="diagram_kit",
        description="Code-driven diagram rendering, screenshotting and style checks",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser = subparsers.add_parser(
        "build", help="Render a spec to dist/diagrams/<slug>.html and diagrams/<slug>.png"
    )
    build_parser.add_argument(
        "spec", help="Spec module (diagram_specs.verify_inside_loop) or path to a .py file"
    )
    build_parser.add_argument(
        "--no-screenshot", action="store_true", help="Only render the HTML, skip PNG capture"
    )
    build_parser.add_argument("--html-dir", default=None, help="Override HTML output directory")
    build_parser.add_argument("--png-dir", default=None, help="Override PNG output directory")

    check_parser = subparsers.add_parser(
        "check", help="Lint a built HTML file or spec against the design tokens"
    )
    check_parser.add_argument(
        "target", help="Built HTML path or spec (resolves dist/diagrams/<slug>.html)"
    )

    shot_parser = subparsers.add_parser("_screenshot", help=argparse.SUPPRESS)
    shot_parser.add_argument("html")
    shot_parser.add_argument("png")

    inner_check = subparsers.add_parser("_check", help=argparse.SUPPRESS)
    inner_check.add_argument("html")

    paths_parser = subparsers.add_parser("paths", help="Print the built HTML/PNG paths for a spec")
    paths_parser.add_argument("spec")

    return parser


def main(argv=None):
    args = _build_parser().parse_args(argv)
    if args.command == "build":
        try:
            result = build_mod.build(
                args.spec,
                html_dir=args.html_dir,
                png_dir=args.png_dir,
                screenshot=not args.no_screenshot,
            )
        except Exception as error:
            print("diagram_kit build failed: {}".format(error), file=sys.stderr)
            return 1
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "check":
        try:
            html_path = checks.resolve_target(args.target)
        except Exception as error:
            print(str(error), file=sys.stderr)
            return 2
        return checks.cli_check(html_path)
    if args.command == "_screenshot":
        build_mod.capture_png(args.html, args.png)
        return 0
    if args.command == "_check":
        return checks.cli_check(args.html)
    if args.command == "paths":
        spec = load_spec(args.spec)
        print(
            json.dumps(
                {
                    "slug": spec["slug"],
                    "html": str(build_mod.REPO_ROOT / "dist" / "diagrams" / (spec["slug"] + ".html")),
                    "png": str(build_mod.REPO_ROOT / "diagrams" / (spec["slug"] + ".png")),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
