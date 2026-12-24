from matrix.derive import derive_method_stats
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


def make_method(method_id):
    return Method(method_id, f"问题 {method_id}", f"方法 {method_id}")


def make_source(source_id, group, evidence):
    return Source(
        id=source_id,
        group=group,
        org="Example Org",
        author=None,
        title=f"来源 {source_id}",
        url=f"https://example.com/{source_id}",
        format=SourceFormat.ARTICLE,
        evidence=evidence,
        published=None,
        accessed="2026-12-24",
        note=None,
    )


def make_claim(claim_id, source_id, method_id):
    return Claim(
        id=claim_id,
        source_id=source_id,
        method_id=method_id,
        quote="原话。",
        quote_kind=QuoteKind.DIRECT,
        translation=None,
        locator="第 1 节",
        meaning="含义。",
        applies_when="条件。",
        limits="代价。",
    )


def test_same_source_multiple_claims_counts_once():
    dataset = Dataset(
        methods=(make_method("m-one"),),
        sources=(
            make_source("s-one", SourceGroup.KOL, Evidence.FIRST_PARTY),
            make_source("s-two", SourceGroup.KOL, Evidence.FIRST_PARTY),
            make_source("s-unused", SourceGroup.AI_VENDOR, Evidence.PRODUCT),
        ),
        claims=(
            make_claim("c-one", "s-one", "m-one"),
            make_claim("c-two", "s-one", "m-one"),
            make_claim("c-three", "s-two", "m-one"),
        ),
    )

    stats = derive_method_stats(dataset)[0]

    assert stats.source_count == 2
    assert stats.claim_count == 3
    assert stats.group_count == 1


def test_group_count_uses_distinct_source_groups():
    dataset = Dataset(
        methods=(make_method("m-one"),),
        sources=(
            make_source("s-kol-a", SourceGroup.KOL, Evidence.FIRST_PARTY),
            make_source("s-kol-b", SourceGroup.KOL, Evidence.FIRST_PARTY),
            make_source("s-china", SourceGroup.CHINA_COMPANY, Evidence.PRODUCT),
        ),
        claims=(
            make_claim("c-one", "s-kol-a", "m-one"),
            make_claim("c-two", "s-kol-b", "m-one"),
            make_claim("c-three", "s-china", "m-one"),
        ),
    )

    stats = derive_method_stats(dataset)[0]

    assert stats.source_count == 3
    assert stats.group_count == 2


def test_evidence_counts_claim_totals_by_source_tier():
    dataset = Dataset(
        methods=(make_method("m-one"),),
        sources=(
            make_source("s-first", SourceGroup.KOL, Evidence.FIRST_PARTY),
            make_source("s-product", SourceGroup.AI_VENDOR, Evidence.PRODUCT),
            make_source("s-secondary", SourceGroup.CHINA_COMPANY, Evidence.SECONDARY),
        ),
        claims=(
            make_claim("c-one", "s-first", "m-one"),
            make_claim("c-two", "s-first", "m-one"),
            make_claim("c-three", "s-product", "m-one"),
            make_claim("c-four", "s-secondary", "m-one"),
        ),
    )

    stats = derive_method_stats(dataset)[0]

    assert stats.evidence_counts == {
        "first-party": 2,
        "company-official": 0,
        "product": 1,
        "secondary": 1,
    }
    assert list(stats.evidence_counts) == ["first-party", "company-official", "product", "secondary"]


def test_method_without_claims_has_zero_counts():
    dataset = Dataset(
        methods=(make_method("m-empty"),),
        sources=(make_source("s-one", SourceGroup.KOL, Evidence.FIRST_PARTY),),
        claims=(),
    )

    stats = derive_method_stats(dataset)[0]

    assert stats.source_count == 0
    assert stats.group_count == 0
    assert stats.claim_count == 0
    assert stats.evidence_counts == {
        "first-party": 0,
        "company-official": 0,
        "product": 0,
        "secondary": 0,
    }


def test_methods_sorted_by_group_then_source_then_input_order():
    methods = (
        make_method("m-alpha"),
        make_method("m-beta"),
        make_method("m-gamma"),
        make_method("m-delta"),
        make_method("m-epsilon"),
        make_method("m-zeta"),
        make_method("m-empty"),
    )
    sources = (
        make_source("s-a1", SourceGroup.KOL, Evidence.FIRST_PARTY),
        make_source("s-a2", SourceGroup.KOL, Evidence.FIRST_PARTY),
        make_source("s-b1", SourceGroup.AI_VENDOR, Evidence.COMPANY_OFFICIAL),
        make_source("s-b2", SourceGroup.GLOBAL_COMPANY, Evidence.SECONDARY),
        make_source("s-g1", SourceGroup.AI_VENDOR, Evidence.FIRST_PARTY),
        make_source("s-g2", SourceGroup.CHINA_COMPANY, Evidence.PRODUCT),
        make_source("s-g3", SourceGroup.KOL, Evidence.FIRST_PARTY),
        make_source("s-d1", SourceGroup.KOL, Evidence.FIRST_PARTY),
        make_source("s-d2", SourceGroup.KOL, Evidence.FIRST_PARTY),
        make_source("s-e1", SourceGroup.GLOBAL_COMPANY, Evidence.FIRST_PARTY),
        make_source("s-z1", SourceGroup.GLOBAL_COMPANY, Evidence.FIRST_PARTY),
    )
    claims = (
        make_claim("c-a1", "s-a1", "m-alpha"),
        make_claim("c-a2", "s-a2", "m-alpha"),
        make_claim("c-b1", "s-b1", "m-beta"),
        make_claim("c-b2", "s-b2", "m-beta"),
        make_claim("c-g1", "s-g1", "m-gamma"),
        make_claim("c-g2", "s-g2", "m-gamma"),
        make_claim("c-g3", "s-g3", "m-gamma"),
        make_claim("c-d1", "s-d1", "m-delta"),
        make_claim("c-d2", "s-d2", "m-delta"),
        make_claim("c-e1", "s-e1", "m-epsilon"),
        make_claim("c-z1", "s-z1", "m-zeta"),
    )
    dataset = Dataset(methods=methods, sources=sources, claims=claims)

    ordered = derive_method_stats(dataset)

    assert [stats.method.id for stats in ordered] == [
        "m-gamma",
        "m-beta",
        "m-alpha",
        "m-delta",
        "m-epsilon",
        "m-zeta",
        "m-empty",
    ]
    assert [(stats.group_count, stats.source_count) for stats in ordered] == [
        (3, 3),
        (2, 2),
        (1, 2),
        (1, 2),
        (1, 1),
        (1, 1),
        (0, 0),
    ]
