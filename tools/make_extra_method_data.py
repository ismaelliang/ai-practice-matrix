#!/usr/bin/env python3
"""Copy a data directory and append one extra method, source and claim.

Used to prove the views pick up new data without code changes both in pytest
and in the live headless-Chrome verification.
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from matrix.loader import load_dataset  # noqa: E402

METHOD_ID = "extra-verification-method"
SOURCE_ID = "extra-verification-source"
CLAIM_ID = "extra-verification-claim"


def build_extra_data(src_dir, out_dir):
    src = Path(src_dir)
    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(str(out))
    shutil.copytree(str(src), str(out))
    dataset = load_dataset(str(src))
    years = [int(source.published[:4]) for source in dataset.sources if source.published]
    year = (max(years) + 1) if years else 2024
    date = f"{year}-02-15"

    with open(out / "methods.yaml", "a", encoding="utf-8") as handle:
        handle.write(
            "\n"
            f"- id: {METHOD_ID}\n"
            "  problem: 验证新增数据时的第七个问题。\n"
            "  method: 第七个方法：新增数据无需改动前端即可显示。\n"
        )
    (out / "sources").mkdir(exist_ok=True)
    (out / "claims").mkdir(exist_ok=True)
    with open(out / "sources" / "zz-extra-verification.yaml", "w", encoding="utf-8") as handle:
        handle.write(
            f"- id: {SOURCE_ID}\n"
            "  group: ai-vendor\n"
            "  org: Extra Org\n"
            "  author: Extra Author\n"
            "  title: Extra Verification Source\n"
            "  url: https://example.com/extra-verification\n"
            "  format: article\n"
            "  evidence: first-party\n"
            f"  published: {date}\n"
            "  accessed: 2026-12-24\n"
        )
    with open(out / "claims" / "zz-extra-verification.yaml", "w", encoding="utf-8") as handle:
        handle.write(
            f"- id: {CLAIM_ID}\n"
            f"  source_id: {SOURCE_ID}\n"
            f"  method_id: {METHOD_ID}\n"
            "  quote: Extra verification quote.\n"
            "  quote_kind: direct\n"
            "  locator: Section 1\n"
            "  meaning: Extra verification meaning.\n"
            "  applies_when: 新项目并行验证时。\n"
            "  limits: Extra verification limits.\n"
        )
    load_dataset(str(out))
    return out, year, date


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", default=str(REPO_ROOT / "data"))
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out, year, date = build_extra_data(args.src, args.out)
    print(f"wrote {out} with extra method {METHOD_ID}, source {SOURCE_ID} dated {date} ({year})")


if __name__ == "__main__":
    main()
