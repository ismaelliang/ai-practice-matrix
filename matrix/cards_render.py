import json
from typing import Dict, List, Mapping, Optional

from .cards import CardStatus, ComparisonDimension, EntryKind, MethodCard
from .model import Claim, Dataset, Source

_STATUS_LABELS = {
    CardStatus.DRAFT: "草稿",
    CardStatus.TRIAL_BACKED: "试验支撑",
}

_ENTRY_KINDS = (
    EntryKind.STEP,
    EntryKind.PROMPT,
    EntryKind.TEMPLATE,
    EntryKind.CHECK,
    EntryKind.FAILURE_SIGNAL,
    EntryKind.APPLIES_WHEN,
    EntryKind.LIMIT,
)

_DIMENSIONS = (
    ComparisonDimension.COMPLETION_JUDGE,
    ComparisonDimension.LOOP_MECHANISM,
    ComparisonDimension.VERIFICATION_SURFACE,
    ComparisonDimension.TARGET_FORM,
    ComparisonDimension.FAILURE_SIGNALS_COSTS,
    ComparisonDimension.EVIDENCE_GRADE,
)

_TRIAL_FIELDS = ("verdict", "report", "sample", "arms", "cost_usd", "notes", "limitations")


def _escape_inline(value: str) -> str:
    return value.replace("\r\n", " ").replace("\r", " ").replace("\n", " ").replace("|", "\\|")


def _fenced(text: str) -> str:
    longest = 0
    run = 0
    for char in text:
        if char == "`":
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    fence = "`" * max(3, longest + 1)
    return f"{fence}\n{text}\n{fence}"


def _referenced_claim_ids(card: MethodCard) -> List[str]:
    seen = set()
    ordered: List[str] = []
    for entry in card.entries:
        if entry.claim_id not in seen:
            seen.add(entry.claim_id)
            ordered.append(entry.claim_id)
    for point in card.shared_points:
        for claim_id in point.claim_ids:
            if claim_id not in seen:
                seen.add(claim_id)
                ordered.append(claim_id)
    for comparison in card.comparisons:
        for claim_id in comparison.claim_ids:
            if claim_id not in seen:
                seen.add(claim_id)
                ordered.append(claim_id)
    return ordered


def _render_claim(claim: Claim) -> List[str]:
    lines = [
        f"- **主张**：`{claim.id}`",
        f"  - **原文**：{_escape_inline(claim.quote)}",
    ]
    if claim.translation is not None:
        lines.append(f"  - **译文**：{_escape_inline(claim.translation)}")
    locator = _escape_inline(claim.locator) if claim.locator is not None else "未提供"
    lines.extend(
        [
            f"  - **引用方式**：`{claim.quote_kind.value}`",
            f"  - **定位**：{locator}",
        ]
    )
    return lines


def _render_sources(
    card: MethodCard,
    referenced_claim_ids: List[str],
    claims: Dict[str, Claim],
    sources: Dict[str, Source],
) -> str:
    claims_by_source: Dict[str, List[Claim]] = {}
    for claim_id in referenced_claim_ids:
        claim = claims[claim_id]
        claims_by_source.setdefault(claim.source_id, []).append(claim)
    lines = ["## 来源与原文"]
    for source_id in card.source_ids:
        source = sources[source_id]
        author = _escape_inline(source.author) if source.author else "未提供"
        lines.extend(
            [
                "",
                f"### {source.id}",
                "",
                f"- **标题**：{_escape_inline(source.title)}",
                f"- **组织**：{_escape_inline(source.org)}",
                f"- **作者**：{author}",
                f"- **类别**：`{source.group.value}`",
                f"- **证据分级**：`{source.evidence.value}`",
                f"- **链接**：{source.url}",
                "",
            ]
        )
        source_claims = claims_by_source.get(source.id, [])
        if not source_claims:
            lines.append("暂无引用主张。")
            continue
        for claim in source_claims:
            lines.extend(_render_claim(claim))
    return "\n".join(lines)


def _render_entries(card: MethodCard, claims: Dict[str, Claim]) -> str:
    lines = ["## 可执行条目"]
    for kind in _ENTRY_KINDS:
        entries = [entry for entry in card.entries if entry.kind == kind]
        if not entries:
            continue
        lines.extend(["", f"### {kind.value}", ""])
        for entry in entries:
            claim = claims[entry.claim_id]
            locator = _escape_inline(claim.locator) if claim.locator is not None else "未提供"
            lines.extend(
                [
                    f"- **{entry.id}**：{_escape_inline(entry.text)}",
                    f"  - **claim_id**：`{entry.claim_id}`",
                    f"  - **来源**：`{claim.source_id}`",
                    f"  - **定位**：{locator}",
                ]
            )
    return "\n".join(lines)


def _render_shared_points(card: MethodCard) -> str:
    lines = ["## 共同点", ""]
    for point in card.shared_points:
        claim_ids = ", ".join(f"`{claim_id}`" for claim_id in point.claim_ids)
        lines.extend(
            [
                f"- {_escape_inline(point.text)}",
                f"  - **claim_ids**：{claim_ids}",
            ]
        )
    return "\n".join(lines)


def _render_comparisons(card: MethodCard) -> str:
    lines = [
        "## 对比",
        "",
        "| 维度 | 差异 | claim_ids |",
        "|---|---|---|",
    ]
    order = {dimension: index for index, dimension in enumerate(_DIMENSIONS)}
    for comparison in sorted(card.comparisons, key=lambda item: order[item.dimension]):
        claim_ids = ", ".join(f"`{claim_id}`" for claim_id in comparison.claim_ids)
        cells = [
            f"`{_escape_inline(comparison.dimension.value)}`",
            _escape_inline(comparison.text),
            _escape_inline(claim_ids),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _render_nstack(card: MethodCard) -> str:
    candidate = card.nstack_candidate
    snippet = candidate.snippet.strip()
    snippet_block = _fenced(snippet) if snippet else "无"
    return "\n".join(
        [
            "## nstack 候选",
            "",
            f"**目标路径**：`{_escape_inline(candidate.target_path)}`",
            "",
            f"**改动**：{_escape_inline(candidate.change)}",
            "",
            "**片段**：",
            "",
            snippet_block,
            "",
            f"**验证**：{_escape_inline(candidate.verification)}",
        ]
    )


def _format_trial_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return _escape_inline(value)
    if isinstance(value, (int, float)):
        return str(value)
    return _escape_inline(json.dumps(value, ensure_ascii=False, sort_keys=True))


def _render_trial(trial: Optional[Mapping[str, object]]) -> Optional[str]:
    if not isinstance(trial, dict):
        return None
    items = []
    for field in _TRIAL_FIELDS:
        if field in trial and trial[field] is not None:
            items.append(f"- **{field}**：{_format_trial_value(trial[field])}")
    if not items:
        return None
    return "\n".join(["## Trial 结果", ""] + items)


def render_card(card: MethodCard, dataset: Dataset, trial: Optional[Mapping[str, object]] = None) -> str:
    methods = {method.id: method for method in dataset.methods}
    sources = {source.id: source for source in dataset.sources}
    claims = {claim.id: claim for claim in dataset.claims}
    method = methods.get(card.method_id)
    if method is None:
        raise ValueError(f"方法不存在: {card.method_id}")
    referenced_claim_ids = _referenced_claim_ids(card)
    for claim_id in referenced_claim_ids:
        if claim_id not in claims:
            raise ValueError(f"claim 不存在: {claim_id}")
    for source_id in card.source_ids:
        if source_id not in sources:
            raise ValueError(f"来源不存在: {source_id}")
    if trial is None:
        trial = getattr(card, "trial", None)
    groups = {sources[source_id].group for source_id in card.source_ids}
    status_label = _STATUS_LABELS[card.status]
    header = "\n".join(
        [
            f"# 方法卡：{card.method_id}",
            "",
            "本页由 `python3 -m matrix cards build` 从 `data/method_cards/` 生成，请勿手工编辑。",
            "",
            "## 概要",
            "",
            f"- **方法 id**：`{card.method_id}`",
            f"- **状态**：{status_label}（`{card.status.value}`）",
            f"- **共同问题**：{_escape_inline(method.problem)}",
            f"- **归并方法**：{_escape_inline(method.method)}",
            f"- **覆盖**：来源 {len(card.source_ids)} · 类别 {len(groups)} · 条目 {len(card.entries)}",
        ]
    )
    blocks = [
        header,
        _render_sources(card, referenced_claim_ids, claims, sources),
        _render_entries(card, claims),
        _render_shared_points(card),
        _render_comparisons(card),
        _render_nstack(card),
    ]
    trial_block = _render_trial(trial)
    if trial_block is not None:
        blocks.append(trial_block)
    return "\n\n".join(blocks) + "\n"
