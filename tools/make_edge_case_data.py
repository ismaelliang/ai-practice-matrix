#!/usr/bin/env python3
"""Write a small dataset that exercises view edge cases live.

Covers zero-claim methods and sources, missing dates, year-only dates, a
duplicate display name, untagged claims, and scenarios that are absent from
the data. Used by tools/verify_views.py --edge-base.
"""
import argparse
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from matrix.loader import load_dataset  # noqa: E402

FILES = {
    "methods.yaml": """- id: edge-main
  problem: 边界数据的主要问题。
  method: 边界主要方法：验证零主张、仅年份与未标记场景。
- id: edge-empty
  problem: 暂无主张的问题。
  method: 没有冒号的零主张方法
""",
    "sources/sources.yaml": """- id: edge-year-duplicate
  group: ai-vendor
  org: Edge Org
  author: 同名作者
  title: 同名作者的 2026 年来源
  url: https://example.com/edge-year-2026
  format: article
  evidence: product
  published: 2026
  accessed: 2026-12-24
- id: edge-year
  group: global-company
  org: Edge Org
  author: 同名作者
  title: 同名作者的 2024 年来源
  url: https://example.com/edge-year-2024
  format: article
  evidence: secondary
  published: 2024
  accessed: 2026-12-24
- id: edge-undated
  group: kol
  org: Edge Person
  author: Edge Author
  title: 未注明日期的来源
  url: https://example.com/edge-undated
  format: video
  evidence: first-party
  accessed: 2026-12-24
- id: edge-undated-zero
  group: china-company
  org: Edge China
  title: 没有主张的未注明日期来源
  url: https://example.com/edge-undated-zero
  format: docs
  evidence: product
  accessed: 2026-12-24
""",
    "claims/claims.yaml": """- id: edge-claim-tagged
  source_id: edge-year
  method_id: edge-main
  quote: 迁移验证的原话。
  quote_kind: direct
  locator: 第 1 节
  meaning: 迁移时的含义。
  applies_when: 迁移旧系统时。
  limits: 迁移时的代价。
- id: edge-claim-untagged
  source_id: edge-year-duplicate
  method_id: edge-main
  quote: 未标记场景的原话。
  quote_kind: paraphrase
  meaning: 未标记场景的含义。
  applies_when: 你好。
  limits: 未标记场景的代价。
- id: edge-claim-undated
  source_id: edge-undated
  method_id: edge-main
  quote: 未注明日期来源的原话。
  quote_kind: direct
  locator: 00:12
  meaning: 未注明日期来源的含义。
  applies_when: 测试通过时。
  limits: 未注明日期来源的代价。
""",
}


def build_edge_data(out_dir):
    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(str(out))
    (out / "sources").mkdir(parents=True)
    (out / "claims").mkdir(parents=True)
    for relative, text in FILES.items():
        (out / relative).write_text(text, encoding="utf-8")
    load_dataset(str(out))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = build_edge_data(args.out)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
