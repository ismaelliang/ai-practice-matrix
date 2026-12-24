"""Build HTML and PNG outputs for a diagram spec."""

import math
import os
import struct
import subprocess
from pathlib import Path

from .render import REPO_ROOT, load_spec, render_html
from .tokens import CANVAS

DEFAULT_PLAYWRIGHT_PYTHON = "/home/lyc/miniconda3/envs/qt2026/bin/python"
DEFAULT_PLAYWRIGHT_LD_LIBRARY_PATH = "/home/lyc/miniconda3/envs/py312/lib"
REEXEC_ENV = "DIAGRAM_KIT_REEXEC"


def playwright_available():
    try:
        import playwright.sync_api  # noqa: F401
    except Exception:
        return False
    return True


def _playwright_python():
    return os.environ.get("DIAGRAM_KIT_PYTHON", DEFAULT_PLAYWRIGHT_PYTHON)


def _playwright_ld_library_path():
    return os.environ.get(
        "DIAGRAM_KIT_LD_LIBRARY_PATH", DEFAULT_PLAYWRIGHT_LD_LIBRARY_PATH
    )


def run_in_browser_env(args):
    """Re-run ``python -m diagram_kit <args>`` with Playwright's interpreter."""
    if os.environ.get(REEXEC_ENV) == "1":
        raise RuntimeError(
            "Playwright is unavailable in the configured browser environment"
        )
    python = _playwright_python()
    if not Path(python).is_file():
        raise RuntimeError(
            "Playwright python not found at {!r}; set DIAGRAM_KIT_PYTHON".format(python)
        )
    env = os.environ.copy()
    ld_path = _playwright_ld_library_path()
    existing_ld = env.get("LD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = ld_path + (":" + existing_ld if existing_ld else "")
    root = str(REPO_ROOT)
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = root + (":" + existing_pythonpath if existing_pythonpath else "")
    env[REEXEC_ENV] = "1"
    return subprocess.run(
        [python, "-m", "diagram_kit"] + list(args), env=env, cwd=root
    ).returncode


def png_dimensions(path):
    """Read width and height from a PNG IHDR chunk using only stdlib."""
    with open(str(path), "rb") as handle:
        header = handle.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG file: {}".format(path))
    width, height = struct.unpack(">II", header[16:24])
    return {"width": width, "height": height}


def capture_png(html_path, png_path):
    """Screenshot a rendered HTML file at 1600px / 2x, full page."""
    from playwright.sync_api import sync_playwright

    html_path = Path(html_path).resolve()
    png_path = Path(png_path).resolve()
    png_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as runner:
        browser = runner.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport={"width": CANVAS["width"], "height": 1000},
                device_scale_factor=2,
            )
            page.goto(html_path.as_uri(), wait_until="networkidle")
            page.evaluate("document.fonts.ready.then(() => true)")
            page.wait_for_timeout(400)
            metrics = page.evaluate(
                "({width: document.documentElement.scrollWidth, "
                "height: document.documentElement.scrollHeight, "
                "sheetHeight: document.querySelector('.sheet').getBoundingClientRect().height})"
            )
            # Full-page capture never shrinks below the viewport. Short compact
            # sheets should end at their content height, so lower the viewport
            # when the sheet is shorter than the default. Taller sheets keep
            # the same output as before.
            viewport = page.viewport_size
            if viewport and metrics["sheetHeight"] < viewport["height"]:
                page.set_viewport_size(
                    {
                        "width": CANVAS["width"],
                        "height": int(math.ceil(metrics["sheetHeight"])),
                    }
                )
                metrics = page.evaluate(
                    "({width: document.documentElement.scrollWidth, "
                    "height: document.documentElement.scrollHeight})"
                )
            page.screenshot(path=str(png_path), full_page=True)
        finally:
            browser.close()
    return metrics


def build(target, html_dir=None, png_dir=None, screenshot=True):
    spec = load_spec(target)
    slug = spec["slug"]
    html_output = render_html(spec)

    html_root = Path(html_dir) if html_dir else REPO_ROOT / "dist" / "diagrams"
    png_root = Path(png_dir) if png_dir else REPO_ROOT / "diagrams"
    html_root.mkdir(parents=True, exist_ok=True)
    html_path = html_root / "{}.html".format(slug)
    html_path.write_text(html_output, encoding="utf-8")

    result = {
        "slug": slug,
        "html": str(html_path),
        "html_bytes": len(html_output.encode("utf-8")),
    }
    if screenshot:
        png_root.mkdir(parents=True, exist_ok=True)
        png_path = png_root / "{}.png".format(slug)
        if playwright_available():
            capture_png(html_path, png_path)
        else:
            code = run_in_browser_env(
                ["_screenshot", str(html_path), str(png_path)]
            )
            if code != 0:
                raise RuntimeError("screenshot subprocess exited with {}".format(code))
        result["png"] = str(png_path)
        result["png_bytes"] = png_path.stat().st_size
        result["png_dimensions"] = png_dimensions(png_path)
    return result
