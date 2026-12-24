from pathlib import Path

import pytest
import yaml

from matrix.loader import DatasetError, load_dataset
from matrix.model import Evidence, QuoteKind, SourceFormat, SourceGroup

FIXTURES = Path(__file__).parent / "fixtures"


def test_minimal_fixture_loads():
    dataset = load_dataset(str(FIXTURES / "minimal"))
    assert len(dataset.methods) == 1
    assert len(dataset.sources) == 1
    assert len(dataset.claims) == 1
    method = dataset.methods[0]
    assert method.id == "align-goal-before-building"
    assert method.problem == "Agent 不清楚要做什么，容易直接写偏。"
    assert method.method == "先对齐目标再动手：写清意图、规格、边界和验收条件；大任务先拆阶段或出计划。"
    source = dataset.sources[0]
    assert source.id == "example-source"
    assert source.group is SourceGroup.KOL
    assert source.evidence is Evidence.FIRST_PARTY
    assert source.format is SourceFormat.ARTICLE
    assert source.org == "Example Org"
    assert source.title == "示例来源"
    assert source.url == "https://example.com/example-article"
    assert source.accessed == "2026-12-24"
    assert source.author is None
    assert source.published is None
    assert source.note is None
    claim = dataset.claims[0]
    assert claim.id == "example-claim"
    assert claim.source_id == "example-source"
    assert claim.method_id == "align-goal-before-building"
    assert claim.quote == "先写清验收条件，再让 Agent 动手。"
    assert claim.quote_kind is QuoteKind.DIRECT
    assert claim.locator == "第 1 节"
    assert claim.translation is None
    assert claim.meaning == "动手前先定义可验收的目标。"
    assert claim.applies_when == "任务目标模糊、容易写偏时。"
    assert claim.limits == "目标本身不清楚时，先与需求方对齐。"


def test_paraphrase_fixture_loads():
    dataset = load_dataset(str(FIXTURES / "paraphrase"))
    assert len(dataset.methods) == 1
    assert len(dataset.sources) == 2
    assert len(dataset.claims) == 1
    assert [source.id for source in dataset.sources] == ["source-with-claim", "source-no-claims"]
    populated = dataset.sources[0]
    assert populated.author == "示例作者"
    assert populated.published == "2026"
    assert populated.note == "视频内容，无逐字字幕"
    claim = dataset.claims[0]
    assert claim.quote_kind is QuoteKind.PARAPHRASE
    assert claim.locator is None
    assert claim.translation == "交付前自己跑测试并修正失败。"


INVALID_CASES = [
    ("missing-required", "methods.yaml", "method-missing-problem", "problem"),
    ("invalid-enum", "sources/bad.yaml", "source-bad-group", "group"),
    ("duplicate-id", "methods.yaml", "dup-method", "id"),
    ("dangling-source", "claims/bad.yaml", "claim-dangling-source", "source_id"),
    ("dangling-method", "claims/bad.yaml", "claim-dangling-method", "method_id"),
    ("bad-url", "sources/bad.yaml", "source-bad-url", "url"),
    ("direct-missing-locator", "claims/bad.yaml", "claim-missing-locator", "locator"),
]


@pytest.mark.parametrize("case,relative_path,record_id,field", INVALID_CASES)
def test_invalid_fixture_reports_exactly_one_error(case, relative_path, record_id, field):
    with pytest.raises(DatasetError) as excinfo:
        load_dataset(str(FIXTURES / "invalid" / case))
    errors = excinfo.value.errors
    assert len(errors) == 1
    error = errors[0]
    assert error.record_id == record_id
    assert error.field == field
    assert error.path == str(FIXTURES / "invalid" / case / relative_path)


def write_yaml(tmp_path, relative_path, data):
    path = tmp_path / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        yaml.safe_dump(data, handle, allow_unicode=True, sort_keys=False)
    return path


def valid_method():
    return {"id": "method-one", "problem": "共同问题。", "method": "某个方法。"}


def valid_source(source_id="source-one"):
    return {
        "id": source_id,
        "group": "kol",
        "org": "Example Org",
        "title": "示例来源",
        "url": "https://example.com/x",
        "format": "article",
        "evidence": "first-party",
        "accessed": "2026-12-24",
    }


def valid_claim(**overrides):
    claim = {
        "id": "claim-one",
        "source_id": "source-one",
        "method_id": "method-one",
        "quote": "一段原话。",
        "quote_kind": "direct",
        "locator": "第 1 节",
        "meaning": "含义。",
        "applies_when": "条件。",
        "limits": "代价。",
    }
    claim.update(overrides)
    return claim


def test_direct_claim_with_blank_locator_fails(tmp_path):
    write_yaml(tmp_path, "methods.yaml", [valid_method()])
    write_yaml(tmp_path, "sources/sources.yaml", [valid_source()])
    write_yaml(tmp_path, "claims/claims.yaml", [valid_claim(locator="")])
    with pytest.raises(DatasetError) as excinfo:
        load_dataset(str(tmp_path))
    assert [error.field for error in excinfo.value.errors] == ["locator"]


def test_duplicate_source_id_across_files_fails(tmp_path):
    write_yaml(tmp_path, "methods.yaml", [valid_method()])
    write_yaml(tmp_path, "sources/a.yaml", [valid_source("dup-source")])
    write_yaml(tmp_path, "sources/b.yaml", [valid_source("dup-source")])
    with pytest.raises(DatasetError) as excinfo:
        load_dataset(str(tmp_path))
    errors = excinfo.value.errors
    assert len(errors) == 1
    error = errors[0]
    assert error.record_id == "dup-source"
    assert error.field == "id"
    assert "重复" in error.message
    assert error.path == str(tmp_path / "sources" / "b.yaml")


def test_unknown_field_rejected(tmp_path):
    write_yaml(tmp_path, "methods.yaml", [dict(valid_method(), extra="多余")])
    with pytest.raises(DatasetError) as excinfo:
        load_dataset(str(tmp_path))
    errors = excinfo.value.errors
    assert len(errors) == 1
    assert errors[0].field == "extra"
    assert errors[0].message == "未知字段"


def test_source_without_claims_loads(tmp_path):
    write_yaml(tmp_path, "methods.yaml", [valid_method()])
    write_yaml(tmp_path, "sources/sources.yaml", [valid_source()])
    dataset = load_dataset(str(tmp_path))
    assert len(dataset.methods) == 1
    assert len(dataset.sources) == 1
    assert dataset.claims == ()


def test_blank_optional_source_fields_are_none(tmp_path):
    write_yaml(tmp_path, "methods.yaml", [valid_method()])
    write_yaml(tmp_path, "sources/sources.yaml", [dict(valid_source(), author="  ", published="", note=None)])
    dataset = load_dataset(str(tmp_path))
    source = dataset.sources[0]
    assert source.author is None
    assert source.published is None
    assert source.note is None
