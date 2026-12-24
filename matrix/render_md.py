from typing import Dict, List, Tuple

from .derive import MethodStats, derive_method_stats
from .model import Claim, Dataset, Evidence, QuoteKind, Source, SourceGroup


def _escape_inline(value: str) -> str:
    return value.replace("\r\n", " ").replace("\r", " ").replace("\n", " ").replace("|", "\\|")


def _format_coverage(stats: MethodStats) -> str:
    return f"来源 {stats.source_count} · 类别 {stats.group_count} · 主张 {stats.claim_count}"


def _format_evidence(evidence_counts: Dict[str, int]) -> str:
    parts = [
        f"{tier.value} {evidence_counts.get(tier.value, 0)}"
        for tier in Evidence
        if evidence_counts.get(tier.value, 0) > 0
    ]
    return " · ".join(parts) if parts else "无"


def _render_overview(stats_list: Tuple[MethodStats, ...]) -> str:
    lines = [
        "| 共同问题 | 归并方法 | 来源覆盖 | 证据构成 |",
        "|---|---|---|---|",
    ]
    for stats in stats_list:
        cells = [
            _escape_inline(stats.method.problem),
            _escape_inline(stats.method.method),
            _format_coverage(stats),
            _format_evidence(stats.evidence_counts),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _render_claim(claim: Claim, source: Source) -> str:
    kind = "转述" if claim.quote_kind is QuoteKind.PARAPHRASE else "直接引语"
    lines = [f"- **原话**（{kind}）：{_escape_inline(claim.quote)}"]
    if claim.translation is not None:
        lines.append(f"  - **译文**：{_escape_inline(claim.translation)}")
    locator = _escape_inline(claim.locator) if claim.locator is not None else "未提供"
    lines.extend(
        [
            f"  - **来源**：[{_escape_inline(source.title)}]({source.url})",
            f"  - **定位**：{locator}",
            f"  - **证据分级**：`{source.evidence.value}`",
            f"  - **含义**：{_escape_inline(claim.meaning)}",
            f"  - **适用条件**：{_escape_inline(claim.applies_when)}",
            f"  - **代价**：{_escape_inline(claim.limits)}",
        ]
    )
    return "\n".join(lines)


def _render_method(index, stats: MethodStats, claims: List[Claim], sources: Dict[str, Source]) -> List[str]:
    blocks = [
        "\n".join(
            [
                f"## {index}. {stats.method.id}",
                "",
                f"- **共同问题**：{_escape_inline(stats.method.problem)}",
                f"- **归并方法**：{_escape_inline(stats.method.method)}",
                f"- **来源覆盖**：{_format_coverage(stats)}",
                f"- **证据构成**：{_format_evidence(stats.evidence_counts)}",
            ]
        )
    ]
    if not claims:
        blocks.append("暂无来源主张。")
        return blocks
    grouped = {group: [] for group in SourceGroup}
    for claim in claims:
        grouped[sources[claim.source_id].group].append(claim)
    for group in SourceGroup:
        group_claims = grouped[group]
        if not group_claims:
            continue
        entries = [f"### {group.value}"]
        entries.extend(_render_claim(claim, sources[claim.source_id]) for claim in group_claims)
        blocks.append("\n\n".join(entries))
    return blocks


def render_markdown(dataset: Dataset) -> str:
    stats_list = derive_method_stats(dataset)
    sources = {source.id: source for source in dataset.sources}
    claims_by_method: Dict[str, List[Claim]] = {}
    for claim in dataset.claims:
        claims_by_method.setdefault(claim.method_id, []).append(claim)
    blocks = [
        "\n".join(
            [
                "# AI 实践矩阵",
                "",
                "本页由 `python3 -m matrix build` 从 `data/` 生成，请勿手工编辑。以下计数只反映当前已收集样本的覆盖情况，不是全行业统计。",
            ]
        ),
        _render_overview(stats_list),
    ]
    for index, stats in enumerate(stats_list, 1):
        claims = claims_by_method.get(stats.method.id, [])
        blocks.extend(_render_method(index, stats, claims, sources))
    return "\n\n".join(blocks) + "\n"
