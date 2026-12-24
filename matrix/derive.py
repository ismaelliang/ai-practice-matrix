from dataclasses import dataclass
from typing import Dict, List, Tuple

from .model import Claim, Dataset, Evidence, Method


@dataclass(frozen=True)
class MethodStats:
    method: Method
    source_count: int
    group_count: int
    claim_count: int
    evidence_counts: Dict[str, int]


def derive_method_stats(dataset: Dataset) -> Tuple[MethodStats, ...]:
    sources = {source.id: source for source in dataset.sources}
    claims_by_method: Dict[str, List[Claim]] = {}
    for claim in dataset.claims:
        claims_by_method.setdefault(claim.method_id, []).append(claim)
    result = []
    for method in dataset.methods:
        claims = claims_by_method.get(method.id, [])
        source_ids = {claim.source_id for claim in claims}
        groups = {sources[source_id].group for source_id in source_ids}
        evidence_counts = {tier.value: 0 for tier in Evidence}
        for claim in claims:
            evidence_counts[sources[claim.source_id].evidence.value] += 1
        result.append(
            MethodStats(
                method=method,
                source_count=len(source_ids),
                group_count=len(groups),
                claim_count=len(claims),
                evidence_counts=evidence_counts,
            )
        )
    return tuple(sorted(result, key=lambda stats: (-stats.group_count, -stats.source_count)))
