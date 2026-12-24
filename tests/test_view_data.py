import copy
import json
import re
import shutil
from pathlib import Path

import pytest

from matrix.derive import derive_method_stats
from matrix.loader import load_dataset
from matrix.model import (
    Claim,
    Dataset,
    Evidence,
    Method,
    QuoteKind,
    Source,
    SourceFormat,
    SourceGroup,
)
from matrix.scenarios import tag_applies_when
from matrix.view_data import (
    build_view_data,
    derive_method_label,
    export_view_data,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
VIEWS_DIR = REPO_ROOT / "views"


def make_method(method_id, problem=None, method=None):
    return Method(method_id, problem or f"问题 {method_id}", method or f"方法 {method_id}")


def make_source(
    source_id,
    group=SourceGroup.KOL,
    evidence=Evidence.FIRST_PARTY,
    published=None,
    author=None,
    org="Example Org",
    title=None,
    fmt=SourceFormat.ARTICLE,
):
    return Source(
        id=source_id,
        group=group,
        org=org,
        author=author,
        title=title or f"来源 {source_id}",
        url=f"https://example.com/{source_id}",
        format=fmt,
        evidence=evidence,
        published=published,
        accessed="2026-12-24",
        note=None,
    )


def make_claim(claim_id, source_id, method_id, applies_when="你好。", translation=None):
    return Claim(
        id=claim_id,
        source_id=source_id,
        method_id=method_id,
        quote="原话。",
        quote_kind=QuoteKind.DIRECT,
        translation=translation,
        locator="第 1 节",
        meaning="含义。",
        applies_when=applies_when,
        limits="代价。",
    )


def test_repo_view_data_matches_dataset_and_derive():
    dataset = load_dataset(str(DATA_DIR))
    stats_list = derive_method_stats(dataset)
    view = build_view_data(dataset)

    counts = view["meta"]["counts"]
    assert counts["methods"] == len(dataset.methods)
    assert counts["sources"] == len(dataset.sources)
    assert counts["claims"] == len(dataset.claims)
    assert counts["dated_sources"] + counts["undated_sources"] == counts["sources"]
    assert counts["dated_claims"] + counts["undated_claims"] == counts["claims"]
    assert counts["sources_without_claims"] == sum(
        1 for source in dataset.sources
        if not any(claim.source_id == source.id for claim in dataset.claims)
    )

    assert [method["id"] for method in view["methods"]] == [
        stats.method.id for stats in stats_list
    ]
    for view_method, stats in zip(view["methods"], stats_list):
        assert view_method["label"] == derive_method_label(stats.method)
        assert view_method["problem"] == stats.method.problem
        assert view_method["method"] == stats.method.method
        assert view_method["source_count"] == stats.source_count
        assert view_method["group_count"] == stats.group_count
        assert view_method["claim_count"] == stats.claim_count
        assert view_method["evidence_counts"] == stats.evidence_counts
        assert len(view_method["group_counts"]) == stats.group_count
        assert sum(view_method["group_counts"].values()) == stats.source_count
        assert sum(view_method["source_claim_counts"].values()) == stats.claim_count
        assert len(view_method["claim_ids"]) == stats.claim_count
        assert len(view_method["source_ids"]) == stats.source_count
        assert (
            view_method["dated_source_count"]
            + view_method["undated_source_count"]
            == stats.source_count
        )

    assert {source["id"] for source in view["sources"]} == {
        source.id for source in dataset.sources
    }
    assert {claim["id"] for claim in view["claims"]} == {
        claim.id for claim in dataset.claims
    }
    assert len(view["claims"]) == len(dataset.claims)
    claim_by_id = {claim["id"]: claim for claim in view["claims"]}
    for source in dataset.sources:
        record = next(s for s in view["sources"] if s["id"] == source.id)
        assert record["group"] == source.group.value
        assert record["evidence"] == source.evidence.value
        assert record["format"] == source.format.value
        assert record["published"] == source.published
        assert record["url"] == source.url
        assert record["claim_count"] == len(record["claim_ids"])
        assert record["method_counts"] == {
            mid: sum(1 for cid in record["claim_ids"] if claim_by_id[cid]["method_id"] == mid)
            for mid in record["method_ids"]
        }
    for claim in dataset.claims:
        record = claim_by_id[claim.id]
        assert record["scenarios"] == tag_applies_when(claim.applies_when)
        assert record["quote"] == claim.quote
        assert record["translation"] == claim.translation
        assert record["locator"] == claim.locator

    assert len(view["quarters"]) >= 1
    assert view["quarters"][0]["key"] == "2024Q1"
    assert view["quarters"][-1]["key"] == "2026Q4"
    assert view["meta"]["date_range"] == {"min": "2024-03-02", "max": "2026-12-20"}

    edge_weight = {}
    for edge in view["edges"]["source_method"]:
        edge_weight[(edge["source"], edge["method"])] = edge["weight"]
        assert edge["weight"] == len(edge["claim_ids"])
    for claim in dataset.claims:
        assert edge_weight[(claim.source_id, claim.method_id)] >= 1

    scenario_tags = sum(len(claim["scenarios"]) for claim in view["claims"])
    assert counts["scenario_tags"] == scenario_tags
    assert sum(item["claim_count"] for item in view["scenarios"]) == scenario_tags
    assert counts["tagged_claims"] + counts["untagged_claims"] == counts["claims"]
    assert view["meta"]["provisional_note"]


def test_scenario_tagging_is_deterministic():
    dataset = load_dataset(str(DATA_DIR))
    first = build_view_data(dataset)
    second = build_view_data(dataset)
    assert json.dumps(first, ensure_ascii=False) == json.dumps(second, ensure_ascii=False)


def test_method_label_derivation_falls_back_to_problem_then_id():
    assert derive_method_label(Method("a", "问题", "短标签：详细说明")) == "短标签"
    assert derive_method_label(Method("b", "问题", "Short label: details")) == "Short label"
    assert derive_method_label(Method("c", "共同问题", "没有冒号的方法")) == "共同问题"
    assert derive_method_label(Method("d", "", "没有冒号的方法")) == "d"


def test_missing_year_only_and_duplicate_dates():
    dataset = Dataset(
        methods=(make_method("m-one", method="方法一：说明"), make_method("m-empty")),
        sources=(
            make_source("s-dated", published="2025-05-04", author="同名作者"),
            make_source("s-year", published="2024", group=SourceGroup.AI_VENDOR),
            make_source("s-undated", published=None),
            make_source(
                "s-duplicate", published="2024-02-09", author="同名作者",
                group=SourceGroup.GLOBAL_COMPANY,
            ),
            make_source("s-zero", published="2026-01-01", group=SourceGroup.CHINA_COMPANY),
        ),
        claims=(
            make_claim("c-dated", "s-dated", "m-one", applies_when="测试通过时。"),
            make_claim("c-year", "s-year", "m-one", applies_when="你好。"),
            make_claim("c-undated", "s-undated", "m-one", applies_when="迁移时。"),
            make_claim("c-duplicate", "s-duplicate", "m-one", applies_when="新项目。"),
        ),
    )
    view = build_view_data(dataset)
    counts = view["meta"]["counts"]
    assert counts["dated_sources"] == 4
    assert counts["quarter_dated_sources"] == 3
    assert counts["year_only_sources"] == 1
    assert counts["undated_sources"] == 1
    assert counts["untagged_claims"] == 1
    assert counts["sources_without_claims"] == 1

    assert view["meta"]["date_range"] == {"min": "2024", "max": "2026-01-01"}
    assert [q["key"] for q in view["quarters"]] == [
        "2024Q1", "2024Q2", "2024Q3", "2024Q4",
        "2025Q1", "2025Q2", "2025Q3", "2025Q4",
        "2026Q1",
    ]
    sources = {source["id"]: source for source in view["sources"]}
    assert sources["s-year"]["published"] == "2024"
    assert sources["s-year"]["date_precision"] == "year"
    assert sources["s-year"]["quarter"] is None
    assert sources["s-undated"]["published"] is None
    assert sources["s-undated"]["date_precision"] is None
    assert sources["s-undated"]["quarter"] is None
    assert sources["s-dated"]["quarter"] == "2025Q2"

    duplicates = [s for s in view["sources"] if s["base_label"] == "同名作者"]
    assert len(duplicates) == 2
    assert len({s["label"] for s in duplicates}) == 2
    assert all(s["label_disambiguated"] for s in duplicates)
    assert all(re.search(r"\d{4}", s["label"]) for s in duplicates)
    assert sources["s-zero"]["claim_count"] == 0
    assert sources["s-zero"]["method_counts"] == {}
    assert sources["s-zero"]["dominant_scenario"] is None

    method = view["methods"][0]
    assert method["id"] == "m-one"
    assert len(method["source_ids"]) == method["source_count"]
    assert len(set(method["source_ids"])) == method["source_count"]
    # Year-only dates sort by their lower bound (start of year).
    assert method["first_dated"]["source_id"] == "s-year"
    assert method["first_dated"]["date"] == "2024"
    assert method["group_arrivals"][0]["group"] == "ai-vendor"
    assert method["group_arrivals"][0]["date"] == "2024"
    assert method["group_arrivals"][0]["quarter"] is None
    assert method["group_arrivals"][1]["group"] == "global-company"
    assert method["group_arrivals"][1]["date"] == "2024-02-09"
    assert method["group_arrivals"][2]["group"] == "kol"
    assert method["undated_groups"] == []  # kol already has a dated source
    empty = view["methods"][1]
    assert empty["first_dated"] is None
    assert empty["group_arrivals"] == []
    assert empty["undated_groups"] == []
    assert empty["claim_count"] == 0

    ordered = view["claims"]
    assert ordered[1]["scenarios"] == []
    assert next(c for c in ordered if c["id"] == "c-year")["scenarios"] == []
    assert next(c for c in ordered if c["id"] == "c-dated")["scenarios"][0]["id"] == "verify-testing"
    assert view["dimensions"]["scenario"]["untagged"]["claim_count"] == 1


def test_method_with_only_undated_sources_lists_undated_groups():
    dataset = Dataset(
        methods=(make_method("m-one"),),
        sources=(
            make_source("s-undated", group=SourceGroup.AI_VENDOR, published=None),
            make_source("s-dated", group=SourceGroup.KOL, published="2024-07-01"),
        ),
        claims=(
            make_claim("c-one", "s-undated", "m-one"),
            make_claim("c-two", "s-dated", "m-one"),
        ),
    )
    view = build_view_data(dataset)
    method = view["methods"][0]
    assert method["first_dated"]["source_id"] == "s-dated"
    assert method["undated_groups"] == ["ai-vendor"]
    assert [arrival["group"] for arrival in method["group_arrivals"]] == ["kol"]


def test_zero_dated_sources_has_no_quarters_or_range():
    dataset = Dataset(
        methods=(make_method("m-one"),),
        sources=(make_source("s-undated", published=None),),
        claims=(make_claim("c-one", "s-undated", "m-one"),),
    )
    view = build_view_data(dataset)
    assert view["quarters"] == []
    assert view["meta"]["date_range"] is None
    assert view["meta"]["counts"]["dated_sources"] == 0
    assert view["methods"][0]["first_dated"] is None
    assert view["methods"][0]["group_arrivals"] == []
    assert view["methods"][0]["undated_groups"] == ["kol"]
    assert view["dated_source_ids"] == []
    assert view["undated_source_ids"] == ["s-undated"]
    assert view["meta"]["counts"]["undated_claims"] == 1


def test_export_view_data_raises_on_invalid_dir():
    from matrix.loader import DatasetError

    with pytest.raises(DatasetError):
        export_view_data(str(REPO_ROOT / "tests" / "fixtures" / "invalid" / "bad-url"))


def _append_yaml_list(path, record):
    text = path.read_text(encoding="utf-8")
    lines = [f"- id: {record['id']}"]
    for key, value in record.items():
        if key == "id":
            continue
        if "\n" in str(value):
            lines.append(f"  {key}: |-")
            for part in str(value).splitlines():
                lines.append(f"    {part}")
        else:
            lines.append(f"  {key}: {value}")
    path.write_text(text.rstrip("\n") + "\n" + "\n".join(lines) + "\n", encoding="utf-8")


def test_extra_method_in_temp_data_dir_appears_without_code_change(tmp_path):
    data_dir = tmp_path / "data"
    shutil.copytree(DATA_DIR, data_dir)
    original = load_dataset(str(data_dir))
    original_years = [int(s.published[:4]) for s in original.sources if s.published]
    extra_year = (max(original_years) + 1) if original_years else 2024
    extra_date = f"{extra_year}-02-15"

    _append_yaml_list(
        data_dir / "methods.yaml",
        {
            "id": "extra-seventh-method",
            "problem": "第七个问题。",
            "method": "第七个方法：验证新增数据无需改动前端。",
        },
    )
    sources_dir = data_dir / "sources"
    claims_dir = data_dir / "claims"
    sources_dir.mkdir(exist_ok=True)
    claims_dir.mkdir(exist_ok=True)
    (sources_dir / "zz-extra.yaml").write_text(
        "\n".join(
            [
                "- id: extra-seventh-source",
                "  group: ai-vendor",
                "  org: Extra Org",
                "  author: Extra Author",
                "  title: Extra Source Title",
                "  url: https://example.com/extra-seventh",
                "  format: article",
                "  evidence: first-party",
                f"  published: {extra_date}",
                "  accessed: 2026-12-24",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (claims_dir / "zz-extra.yaml").write_text(
        "\n".join(
            [
                "- id: extra-seventh-claim",
                "  source_id: extra-seventh-source",
                "  method_id: extra-seventh-method",
                "  quote: Extra quote.",
                "  quote_kind: direct",
                "  locator: Section 1",
                "  meaning: Extra meaning.",
                "  applies_when: 新项目并行验证时。",
                "  limits: Extra limits.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    view = export_view_data(str(data_dir))
    assert view["meta"]["counts"]["methods"] == len(original.methods) + 1
    assert view["meta"]["counts"]["sources"] == len(original.sources) + 1
    assert view["meta"]["counts"]["claims"] == len(original.claims) + 1
    extra = next(m for m in view["methods"] if m["id"] == "extra-seventh-method")
    assert extra["label"] == "第七个方法"
    assert extra["source_count"] == 1
    assert extra["claim_count"] == 1
    assert extra["first_dated"]["source_id"] == "extra-seventh-source"
    assert extra["first_dated"]["quarter"] == f"{extra_year}Q1"
    assert view["quarters"][-1]["year"] == extra_year
    extra_source = next(s for s in view["sources"] if s["id"] == "extra-seventh-source")
    assert extra_source["label"] == "Extra Author"
    assert extra_source["claim_count"] == 1
    extra_claim = next(c for c in view["claims"] if c["id"] == "extra-seventh-claim")
    assert extra_claim["scenarios"]
    assert extra_claim["scenarios"][0]["id"] in {s["id"] for s in view["scenarios"]}


def test_frontend_assets_contain_no_matrix_data():
    dataset = load_dataset(str(DATA_DIR))
    view = build_view_data(dataset)
    texts = []
    for path in sorted(VIEWS_DIR.rglob("*")):
        if path.is_file() and path.suffix in {".html", ".css", ".js"}:
            texts.append((str(path.relative_to(REPO_ROOT)), path.read_text(encoding="utf-8")))
    combined = "\n".join(text for _, text in texts)

    forbidden = set()
    for method in view["methods"]:
        forbidden.update([method["id"], method["label"], method["problem"], method["method"]])
    for source in view["sources"]:
        forbidden.update([
            source["id"], source["title"], source["org"], source["base_label"],
            source["label"], source["url"],
        ])
        if source["author"]:
            forbidden.add(source["author"])
    for scenario in view["scenarios"]:
        forbidden.update([scenario["id"], scenario["label"], scenario["description"]])
    for year in sorted({int(s["published"][:4]) for s in view["sources"] if s["published"]}):
        forbidden.add(str(year))
    for quarter in view["quarters"]:
        forbidden.add(quarter["key"])
    for label in view["labels"]["group_short"].values():
        forbidden.add(label)
    for label in view["labels"]["groups"].values():
        forbidden.add(label)
    for label in view["labels"]["evidence"].values():
        forbidden.add(label)
    counts = view["meta"]["counts"]
    forbidden.update([
        f"{counts['methods']} 个方法",
        f"{counts['sources']} 个来源",
        f"{counts['claims']} 条主张",
        f"{counts['scenarios']} 个场景",
    ])

    hits = []
    for name, text in texts:
        for token in sorted(forbidden):
            if token and len(token) >= 2 and token in text:
                hits.append((name, token))
        if re.search(r"20\d{2}Q[1-4]", text):
            hits.append((name, "quarter literal"))
    assert hits == [], f"frontend files contain matrix data: {hits[:20]}"
