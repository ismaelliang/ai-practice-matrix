"""Build the shared view dataset served to the timeline and graph pages.

One owner: the timeline view, the knowledge-graph view and the JSON endpoint
all read the structure returned by :func:`build_view_data`. Views only present
and lay out this data; they do not derive counts, dates, labels or scenarios.
"""

import hashlib
import json
import re
from collections import Counter, OrderedDict
from typing import Dict, List, Optional, Tuple

from .derive import MethodStats, derive_method_stats
from .loader import load_dataset
from .model import (
    Claim,
    Dataset,
    Evidence,
    Method,
    QuoteKind,
    Source,
    SourceFormat,
    SourceGroup,
)
from .scenarios import (
    MAX_TAGS_PER_CLAIM,
    PROVISIONAL_NOTE,
    SCENARIO_RULES,
    RULE_ORDER,
    tag_applies_when,
)

GROUP_ORDER = tuple(group.value for group in SourceGroup)
EVIDENCE_ORDER = tuple(tier.value for tier in Evidence)
FORMAT_ORDER = tuple(fmt.value for fmt in SourceFormat)

GROUP_LABELS = {
    "ai-vendor": "AI 厂商与实验室",
    "kol": "个人实践者（KOL）",
    "global-company": "海外科技大厂",
    "china-company": "国内科技大厂",
}
GROUP_SHORT = {
    "ai-vendor": "AI 厂商",
    "kol": "个人 KOL",
    "global-company": "海外大厂",
    "china-company": "国内大厂",
}
EVIDENCE_LABELS = {
    "first-party": "一手材料",
    "company-official": "公司官方",
    "product": "产品材料",
    "secondary": "二手转述",
}
FORMAT_LABELS = {
    "article": "文章",
    "video": "视频",
    "talk": "演讲",
    "repo": "仓库",
    "docs": "文档",
    "pdf": "PDF",
}
QUOTE_KIND_LABELS = {
    QuoteKind.DIRECT.value: "直接引语",
    QuoteKind.PARAPHRASE.value: "转述",
}
SCENARIO_RULE_NOTE = (
    "每条主张按规则优先级匹配 applies_when 中的关键词，最多取前 2 个命中；"
    "没有命中的主张保持未标记。"
)
ENTITY_RULE_NOTE = (
    "来源主体：KOL 按作者归并（缺少作者时用组织）；其他来源类别按组织归并"
    "（缺少组织时用作者）。同一归并键的来源合为一个主体，可跨多个来源类别。"
)


def _parse_published(published: Optional[str]) -> Optional[Dict[str, object]]:
    """Parse a schema date (``YYYY-MM-DD`` or ``YYYY``) without inventing a day."""
    if not published:
        return None
    if len(published) == 4:
        year = int(published)
        return {
            "raw": published,
            "precision": "year",
            "year": year,
            "quarter": None,
            "lower": (year, 1, 1),
            "upper": (year, 12, 31),
        }
    year = int(published[:4])
    month = int(published[5:7])
    day = int(published[8:10])
    quarter = (month - 1) // 3 + 1
    return {
        "raw": published,
        "precision": "day",
        "year": year,
        "quarter": f"{year}Q{quarter}",
        "lower": (year, month, day),
        "upper": (year, month, day),
    }


def _quarter_key(year: int, month: int) -> str:
    return f"{year}Q{(month - 1) // 3 + 1}"


def _build_quarters(dated_sources: List[Source], parsed: Dict[str, dict]) -> List[dict]:
    plottable = [source for source in dated_sources if parsed[source.id]["precision"] == "day"]
    if not plottable:
        return []
    lowers = [parsed[source.id]["lower"] for source in plottable]
    uppers = [parsed[source.id]["upper"] for source in plottable]
    min_year, min_month, _ = min(lowers)
    max_year, max_month, _ = max(uppers)
    quarters = []
    year, month = min_year, ((min_month - 1) // 3) * 3 + 1
    end = (max_year, ((max_month - 1) // 3) * 3 + 1)
    while (year, month) <= end:
        quarter = (month - 1) // 3 + 1
        quarters.append(
            {
                "key": f"{year}Q{quarter}",
                "year": year,
                "quarter": quarter,
                "label": f"{year} Q{quarter}",
            }
        )
        month += 3
        if month > 12:
            month = 1
            year += 1
    return quarters


def derive_method_label(method: Method) -> str:
    """Short display label from data: text before the first colon, else problem, else id."""
    text = method.method.strip()
    positions = [text.find(sep) for sep in ("：", ":") if sep in text]
    if positions:
        prefix = text[: min(positions)].strip()
        if prefix:
            return prefix
    problem = method.problem.strip()
    if problem:
        return problem
    return method.id


def _base_source_label(source: Source) -> str:
    label = (source.author or "").strip() or source.org.strip() or source.id
    if "," in label:
        first = label.split(",", 1)[0].strip()
        if first:
            label = f"{first} 等"
    for open_mark, close_mark in (("（", "）"), ("(", ")")):
        if open_mark in label and close_mark in label:
            head = label.split(open_mark, 1)[0].strip()
            if head:
                label = head
            break
    return label


SHORT_TITLE_WIDTH = 26


def _char_display_width(char: str) -> int:
    return 2 if ord(char) > 0x2E80 else 1


def _display_width(text: str) -> int:
    return sum(_char_display_width(char) for char in text)


def _truncate_title(text: str, width: int) -> str:
    if _display_width(text) <= width:
        return text
    budget = max(1, width - 1)
    kept = []
    used = 0
    for char in text:
        step = _char_display_width(char)
        if used + step > budget:
            break
        kept.append(char)
        used += step
    return "".join(kept).rstrip() + "…"


def _short_title_source(source: Source, base_label: str) -> str:
    title = re.sub(r"\s+", " ", source.title or "").strip()
    for candidate in (source.org, source.author, base_label):
        prefix = re.sub(r"\s+", " ", candidate or "").strip()
        if not prefix or not title.lower().startswith(prefix.lower()):
            continue
        rest = title[len(prefix):]
        match = re.match(r"^\s*[|｜]\s*(.+)$", rest)
        if match:
            stripped = match.group(1).strip()
            if stripped:
                title = stripped
                break
    return title


def _unique_short_titles(
    group_sources: List[Source], titles: Dict[str, str]
) -> Dict[str, str]:
    ids = sorted(source.id for source in group_sources)
    short = {sid: _truncate_title(titles[sid], SHORT_TITLE_WIDTH) for sid in ids}
    limit = SHORT_TITLE_WIDTH
    max_width = max((_display_width(titles[sid]) for sid in ids), default=limit)
    while limit < max_width and len(set(short.values())) < len(short):
        limit = min(max_width, limit + 2)
        counts = Counter(short.values())
        for sid in ids:
            if counts[short[sid]] > 1:
                short[sid] = _truncate_title(titles[sid], limit)
    counts = Counter(short.values())
    if any(count > 1 for count in counts.values()):
        for value, count in counts.items():
            if count <= 1:
                continue
            same = sorted(sid for sid in ids if short[sid] == value)
            for index, sid in enumerate(same, 1):
                short[sid] = f"{value} ({index})"
    return short


def _resolve_source_labels(
    sources: List[Source],
) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, str], Dict[str, bool]]:
    bases = {source.id: _base_source_label(source) for source in sources}
    titles = {
        source.id: _short_title_source(source, bases[source.id]) for source in sources
    }
    base_counts = Counter(bases.values())
    short_titles = {
        source.id: _truncate_title(titles[source.id], SHORT_TITLE_WIDTH)
        for source in sources
    }
    duplicate_groups: Dict[str, List[Source]] = {}
    for source in sources:
        if base_counts[bases[source.id]] > 1:
            duplicate_groups.setdefault(bases[source.id], []).append(source)
    for group_sources in duplicate_groups.values():
        short_titles.update(_unique_short_titles(group_sources, titles))
    labels = {}
    for source in sources:
        base = bases[source.id]
        if base_counts[base] > 1:
            labels[source.id] = f"{base} · {short_titles[source.id]}"
        else:
            labels[source.id] = base
    disambiguated = {source_id: labels[source_id] != bases[source_id] for source_id in labels}
    return bases, labels, short_titles, disambiguated


def entity_key_for_source(source: Source) -> str:
    """Entity merge key: KOL by author (fallback org), other groups by org (fallback author)."""
    if source.group.value == SourceGroup.KOL.value:
        return (source.author or "").strip() or source.org.strip() or source.id
    return source.org.strip() or (source.author or "").strip() or source.id


def _entity_display_name(key: str) -> str:
    name = key.strip()
    while True:
        trimmed = re.sub(r"\s*[（(][^（）()]*[）)]\s*$", "", name).strip()
        if not trimmed or trimmed == name:
            break
        name = trimmed
    return name or key


def _entity_slug(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")


def _entity_id(key: str, used_ids) -> str:
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
    slug = _entity_slug(key) or "entity"
    for length in (8, 12, 16, 40):
        candidate = f"{slug}-{digest[:length]}"
        if candidate not in used_ids:
            used_ids.add(candidate)
            return candidate
    raise RuntimeError(f"无法为来源主体生成唯一 id: {key}")


def _build_entities(
    sources: List[Source],
    parsed: Dict[str, dict],
    claims_by_source: Dict[str, List[Claim]],
    method_order: List[str],
) -> List[dict]:
    grouped: "OrderedDict[str, List[Source]]" = OrderedDict()
    for source in sorted(sources, key=lambda item: item.id):
        grouped.setdefault(entity_key_for_source(source), []).append(source)

    names = {key: _entity_display_name(key) for key in grouped}
    name_counts = Counter(names.values())
    for key in list(names):
        if name_counts[names[key]] > 1:
            names[key] = key

    used_ids = set()
    entities = []
    for key, items in grouped.items():
        entity_id = _entity_id(key, used_ids)
        ordered_items = sorted(
            items,
            key=lambda source: (
                (0, parsed[source.id]["lower"], source.id)
                if parsed[source.id] is not None
                else (1, (0, 0, 0), source.id)
            ),
        )
        dated_items = [source for source in items if parsed[source.id] is not None]
        groups = sorted(
            {source.group.value for source in items},
            key=GROUP_ORDER.index,
        )
        orgs = sorted({source.org.strip() for source in items if source.org.strip()})
        method_counts = {method_id: 0 for method_id in method_order}
        claim_count = 0
        for source in items:
            for claim in claims_by_source.get(source.id, []):
                method_counts[claim.method_id] = method_counts.get(claim.method_id, 0) + 1
                claim_count += 1
        nonzero_methods = OrderedDict(
            (method_id, method_counts[method_id])
            for method_id in method_order
            if method_counts.get(method_id)
        )
        if dated_items:
            earliest = min(
                dated_items,
                key=lambda source: (parsed[source.id]["lower"], source.id),
            )
            latest = sorted(
                dated_items,
                key=lambda source: (parsed[source.id]["upper"], source.id),
            )[-1]
            first_date = earliest.published
            last_date = latest.published
            first_precision = parsed[earliest.id]["precision"]
            last_precision = parsed[latest.id]["precision"]
        else:
            first_date = None
            last_date = None
            first_precision = None
            last_precision = None
        entities.append(
            {
                "id": entity_id,
                "key": key,
                "name": names[key],
                "groups": groups,
                "primary_group": groups[0],
                "orgs": orgs,
                "source_ids": [source.id for source in ordered_items],
                "source_count": len(ordered_items),
                "claim_count": claim_count,
                "method_counts": dict(nonzero_methods),
                "method_ids": list(nonzero_methods.keys()),
                "dated_source_count": len(dated_items),
                "undated_source_count": len(items) - len(dated_items),
                "year_only_source_count": sum(
                    1 for source in dated_items if parsed[source.id]["precision"] == "year"
                ),
                "first_date": first_date,
                "last_date": last_date,
                "first_date_precision": first_precision,
                "last_date_precision": last_precision,
            }
        )
    entities.sort(
        key=lambda entity: (
            GROUP_ORDER.index(entity["primary_group"]),
            -entity["claim_count"],
            -entity["source_count"],
            entity["key"],
            entity["id"],
        )
    )
    return entities


def _source_ref(source: Source, parsed: Dict[str, dict]) -> dict:
    info = parsed[source.id]
    return {
        "source_id": source.id,
        "date": source.published,
        "date_precision": info["precision"] if info else None,
        "quarter": info["quarter"] if info else None,
        "group": source.group.value,
        "org": source.org,
        "author": source.author,
        "title": source.title,
    }


def _build_graph_view(
    sources: List[Source],
    claims: List[Claim],
    parsed: Dict[str, dict],
    method_order: List[str],
    bases: Dict[str, str],
) -> dict:
    """Build graph-only source nodes: one node per author/organization label.

    Sources that share a clean author label (e.g. two articles by the same
    person or company) merge into one graph node; claims, methods, scenarios and
    edges are aggregated onto that node. The per-source records stay unchanged
    for the timeline and for claim source links.
    """
    grouped: "OrderedDict[str, List[Source]]" = OrderedDict()
    for source in sorted(sources, key=lambda item: item.id):
        grouped.setdefault(bases[source.id], []).append(source)

    used_ids = set()
    for items in grouped.values():
        if len(items) == 1:
            used_ids.add(items[0].id)

    source_to_node: Dict[str, str] = {}
    node_by_source: Dict[str, dict] = {}
    sources_by_node: Dict[str, List[Source]] = {}
    claims_by_node: Dict[str, List[Claim]] = {}

    node_specs = []
    for key, items in grouped.items():
        if len(items) == 1:
            node_id = items[0].id
        else:
            node_id = _entity_id(key, used_ids)
        ordered_items = sorted(
            items,
            key=lambda source: (
                (0, parsed[source.id]["lower"], source.id)
                if parsed[source.id] is not None
                else (1, (0, 0, 0), source.id)
            ),
        )
        sources_by_node[node_id] = ordered_items
        claims_by_node[node_id] = []
        for source in ordered_items:
            source_to_node[source.id] = node_id
        node_specs.append((node_id, key, ordered_items))

    for claim in claims:
        node_id = source_to_node.get(claim.source_id)
        if node_id is not None:
            claims_by_node[node_id].append(claim)

    graph_sources = []
    for node_id, key, ordered_items in node_specs:
        node_claims = claims_by_node[node_id]
        groups = sorted(
            {source.group.value for source in ordered_items},
            key=GROUP_ORDER.index,
        )
        orgs = sorted({source.org.strip() for source in ordered_items if source.org.strip()})
        evidence_counts = Counter(source.evidence.value for source in ordered_items)
        evidences = sorted(
            evidence_counts,
            key=lambda value: (-evidence_counts[value], EVIDENCE_ORDER.index(value)),
        )
        format_counts = Counter(source.format.value for source in ordered_items)
        formats = sorted(
            format_counts,
            key=lambda value: (-format_counts[value], FORMAT_ORDER.index(value)),
        )
        method_counts = {method_id: 0 for method_id in method_order}
        scenario_counts = {rule["key"]: 0 for rule in SCENARIO_RULES}
        for claim in node_claims:
            method_counts[claim.method_id] = method_counts.get(claim.method_id, 0) + 1
            for tag in tag_applies_when(claim.applies_when):
                scenario_counts[tag["id"]] += 1
        nonzero_methods = OrderedDict(
            (method_id, method_counts[method_id])
            for method_id in method_order
            if method_counts.get(method_id)
        )
        dominant = None
        if any(scenario_counts.values()):
            dominant = max(
                scenario_counts,
                key=lambda scenario_key: (scenario_counts[scenario_key], -RULE_ORDER[scenario_key]),
            )
        dated_items = [source for source in ordered_items if parsed[source.id] is not None]
        if dated_items:
            earliest = min(
                dated_items,
                key=lambda source: (parsed[source.id]["lower"], source.id),
            )
            latest = sorted(
                dated_items,
                key=lambda source: (parsed[source.id]["upper"], source.id),
            )[-1]
            first_date = earliest.published
            last_date = latest.published
        else:
            first_date = None
            last_date = None
        single = ordered_items[0] if len(ordered_items) == 1 else None
        graph_sources.append(
            {
                "id": node_id,
                "label": key,
                "base_label": key,
                "short_title": "",
                "label_disambiguated": False,
                "group": groups[0],
                "groups": groups,
                "evidence": evidences[0],
                "evidences": evidences,
                "format": formats[0],
                "formats": formats,
                "org": orgs[0] if len(orgs) == 1 else " / ".join(orgs),
                "orgs": orgs,
                "author": key,
                "title": single.title if single else None,
                "titles": [source.title for source in ordered_items],
                "url": single.url if single else None,
                "published": single.published if single else None,
                "first_date": first_date,
                "last_date": last_date,
                "note": single.note if single else None,
                "source_count": len(ordered_items),
                "source_ids": [source.id for source in ordered_items],
                "claim_count": len(node_claims),
                "method_counts": dict(nonzero_methods),
                "method_ids": list(nonzero_methods.keys()),
                "scenario_counts": scenario_counts,
                "dominant_scenario": dominant,
                "claim_ids": [claim.id for claim in node_claims],
            }
        )

    graph_grouped: Dict[Tuple[str, str], List[str]] = OrderedDict()
    for claim in claims:
        node_id = source_to_node.get(claim.source_id)
        if node_id is None:
            continue
        graph_grouped.setdefault((node_id, claim.method_id), []).append(claim.id)
    graph_source_method_edges = [
        {
            "source": node_id,
            "method": method_id,
            "weight": len(claim_ids),
            "claim_ids": claim_ids,
        }
        for (node_id, method_id), claim_ids in sorted(graph_grouped.items())
    ]
    return {
        "sources": graph_sources,
        "edges": {"source_method": graph_source_method_edges},
        "source_to_node": source_to_node,
    }


def build_view_data(dataset: Dataset) -> dict:
    """Return the single JSON-serialisable dataset consumed by both views."""
    sources = list(dataset.sources)
    claims = list(dataset.claims)
    stats_list = list(derive_method_stats(dataset))
    method_order = [stats.method.id for stats in stats_list]

    source_by_id = {source.id: source for source in sources}
    parsed = {source.id: _parse_published(source.published) for source in sources}
    dated_sources = [source for source in sources if parsed[source.id] is not None]
    quarter_sources = [s for s in dated_sources if parsed[s.id]["precision"] == "day"]
    year_only_sources = [s for s in dated_sources if parsed[s.id]["precision"] == "year"]
    undated_sources = [source for source in sources if parsed[source.id] is None]

    dated_sorted = sorted(
        dated_sources,
        key=lambda source: (parsed[source.id]["lower"], source.id),
    )
    quarter_sorted = sorted(
        quarter_sources,
        key=lambda source: (parsed[source.id]["lower"], source.id),
    )
    year_only_sorted = sorted(
        year_only_sources,
        key=lambda source: (parsed[source.id]["lower"], source.id),
    )
    undated_sorted = sorted(
        undated_sources,
        key=lambda source: (GROUP_ORDER.index(source.group.value), source.id),
    )

    claims_by_method: Dict[str, List[Claim]] = OrderedDict((mid, []) for mid in method_order)
    claims_by_source: Dict[str, List[Claim]] = {source.id: [] for source in sources}
    for claim in claims:
        claims_by_method.setdefault(claim.method_id, []).append(claim)
        claims_by_source.setdefault(claim.source_id, []).append(claim)

    tags_by_claim: Dict[str, List[dict]] = {}
    for claim in claims:
        tags_by_claim[claim.id] = tag_applies_when(claim.applies_when)

    bases, labels, short_titles, disambiguated = _resolve_source_labels(sources)
    scenario_claim_ids: Dict[str, List[str]] = {rule["key"]: [] for rule in SCENARIO_RULES}
    scenario_source_ids: Dict[str, set] = {rule["key"]: set() for rule in SCENARIO_RULES}
    scenario_method_counts: Dict[str, Dict[str, int]] = {
        rule["key"]: {mid: 0 for mid in method_order} for rule in SCENARIO_RULES
    }
    for claim in claims:
        for tag in tags_by_claim[claim.id]:
            scenario_claim_ids[tag["id"]].append(claim.id)
            scenario_source_ids[tag["id"]].add(claim.source_id)
            scenario_method_counts[tag["id"]][claim.method_id] += 1

    first_dated_for_method: Dict[str, Optional[str]] = {}
    methods = []
    for rank, stats in enumerate(stats_list, 1):
        method = stats.method
        method_claims = claims_by_method.get(method.id, [])
        source_ids = {claim.source_id for claim in method_claims}
        ordered_source_ids = [
            source.id for source in dated_sorted if source.id in source_ids
        ] + [
            source.id for source in undated_sorted if source.id in source_ids
        ]

        first_dated_source = next(
            (source for source in dated_sorted if source.id in source_ids), None
        )
        first_dated_for_method[method.id] = (
            first_dated_source.id if first_dated_source is not None else None
        )

        arrivals = []
        seen_groups = set()
        for source in dated_sorted:
            if source.id not in source_ids:
                continue
            group = source.group.value
            if group in seen_groups:
                continue
            seen_groups.add(group)
            arrivals.append(_source_ref(source, parsed))
        arrivals.sort(
            key=lambda a: (
                parsed[a["source_id"]]["lower"],
                GROUP_ORDER.index(a["group"]),
            )
        )
        undated_groups = sorted(
            {
                source_by_id[sid].group.value
                for sid in source_ids
                if parsed[sid] is None
            }
            - seen_groups,
            key=GROUP_ORDER.index,
        )
        group_counts = Counter(
            source_by_id[sid].group.value for sid in source_ids
        )
        scenario_counts = {rule["key"]: 0 for rule in SCENARIO_RULES}
        for claim in method_claims:
            for tag in tags_by_claim[claim.id]:
                scenario_counts[tag["id"]] += 1
        source_claim_counts = OrderedDict()
        for sid in ordered_source_ids:
            source_claim_counts[sid] = sum(
                1 for claim in method_claims if claim.source_id == sid
            )
        dated_count = sum(1 for sid in source_ids if parsed[sid] is not None)
        quarter_count = sum(
            1 for sid in source_ids if parsed[sid] and parsed[sid]["precision"] == "day"
        )
        methods.append(
            {
                "id": method.id,
                "rank": rank,
                "label": derive_method_label(method),
                "problem": stats.method.problem,
                "method": stats.method.method,
                "source_count": stats.source_count,
                "group_count": stats.group_count,
                "claim_count": stats.claim_count,
                "evidence_counts": dict(stats.evidence_counts),
                "group_counts": {
                    group: group_counts[group]
                    for group in GROUP_ORDER
                    if group_counts.get(group)
                },
                "first_dated": (
                    _source_ref(first_dated_source, parsed)
                    if first_dated_source is not None
                    else None
                ),
                "group_arrivals": arrivals,
                "undated_groups": undated_groups,
                "dated_source_count": dated_count,
                "quarter_source_count": quarter_count,
                "undated_source_count": len(source_ids) - dated_count,
                "source_ids": ordered_source_ids,
                "source_claim_counts": source_claim_counts,
                "claim_ids": [claim.id for claim in method_claims],
                "scenario_counts": scenario_counts,
            }
        )

    first_dated_methods: Dict[str, List[str]] = {source.id: [] for source in sources}
    for method_id in method_order:
        source_id = first_dated_for_method.get(method_id)
        if source_id is not None:
            first_dated_methods[source_id].append(method_id)

    source_records = []
    grouped_claims: Dict[Tuple[str, str], List[str]] = OrderedDict()
    for claim in claims:
        key = (claim.source_id, claim.method_id)
        grouped_claims.setdefault(key, []).append(claim.id)

    for source in sorted(sources, key=lambda item: item.id):
        info = parsed[source.id]
        source_claims = claims_by_source.get(source.id, [])
        method_counts = OrderedDict()
        for method_id in method_order:
            count = len(grouped_claims.get((source.id, method_id), []))
            if count:
                method_counts[method_id] = count
        scenario_counts = {rule["key"]: 0 for rule in SCENARIO_RULES}
        for claim in source_claims:
            for tag in tags_by_claim[claim.id]:
                scenario_counts[tag["id"]] += 1
        dominant = None
        if any(scenario_counts.values()):
            dominant = max(
                scenario_counts,
                key=lambda key: (scenario_counts[key], -RULE_ORDER[key]),
            )
        source_records.append(
            {
                "id": source.id,
                "label": labels[source.id],
                "base_label": bases[source.id],
                "short_title": short_titles[source.id],
                "label_disambiguated": disambiguated[source.id],
                "group": source.group.value,
                "evidence": source.evidence.value,
                "format": source.format.value,
                "org": source.org,
                "author": source.author,
                "title": source.title,
                "url": source.url,
                "published": source.published,
                "date_precision": info["precision"] if info else None,
                "year": info["year"] if info else None,
                "quarter": info["quarter"] if info else None,
                "accessed": source.accessed,
                "note": source.note,
                "claim_count": len(source_claims),
                "method_counts": dict(method_counts),
                "method_ids": list(method_counts.keys()),
                "scenario_counts": scenario_counts,
                "dominant_scenario": dominant,
                "claim_ids": [claim.id for claim in source_claims],
                "first_dated_methods": first_dated_methods[source.id],
            }
        )

    claim_records = []
    for claim in claims:
        claim_records.append(
            {
                "id": claim.id,
                "source_id": claim.source_id,
                "method_id": claim.method_id,
                "quote": claim.quote,
                "quote_kind": claim.quote_kind.value,
                "translation": claim.translation,
                "locator": claim.locator,
                "meaning": claim.meaning,
                "applies_when": claim.applies_when,
                "limits": claim.limits,
                "scenarios": tags_by_claim[claim.id],
            }
        )

    source_method_edges = [
        {
            "source": source_id,
            "method": method_id,
            "weight": len(claim_ids),
            "claim_ids": claim_ids,
        }
        for (source_id, method_id), claim_ids in sorted(grouped_claims.items())
    ]
    method_scenario_edges = []
    for method_id in method_order:
        for rule in SCENARIO_RULES:
            key = rule["key"]
            claim_ids = [
                claim.id
                for claim in claims_by_method.get(method_id, [])
                if any(tag["id"] == key for tag in tags_by_claim[claim.id])
            ]
            if claim_ids:
                method_scenario_edges.append(
                    {
                        "method": method_id,
                        "scenario": key,
                        "weight": len(claim_ids),
                        "claim_ids": claim_ids,
                    }
                )

    scenarios = []
    for priority, rule in enumerate(SCENARIO_RULES):
        key = rule["key"]
        scenarios.append(
            {
                "id": key,
                "label": rule["label"],
                "description": rule["description"],
                "priority": priority,
                "patterns": list(rule["patterns"]),
                "claim_count": len(scenario_claim_ids[key]),
                "source_count": len(scenario_source_ids[key]),
                "method_counts": scenario_method_counts[key],
                "claim_ids": scenario_claim_ids[key],
            }
        )

    group_source_counts = Counter(source.group.value for source in sources)
    group_claim_counts = Counter(
        source_by_id[claim.source_id].group.value for claim in claims
    )
    evidence_source_counts = Counter(source.evidence.value for source in sources)
    evidence_claim_counts = Counter(
        source_by_id[claim.source_id].evidence.value for claim in claims
    )
    untagged_claim_ids = [claim.id for claim in claims if not tags_by_claim[claim.id]]
    tagged_claim_count = len(claims) - len(untagged_claim_ids)
    untagged_source_count = sum(
        1 for record in source_records if record["dominant_scenario"] is None
    )

    date_range = None
    if dated_sources:
        earliest = min(
            dated_sources,
            key=lambda source: (parsed[source.id]["lower"], source.id),
        )
        latest = max(
            dated_sources,
            key=lambda source: (parsed[source.id]["upper"], source.id),
        )
        date_range = {"min": earliest.published, "max": latest.published}

    entities = _build_entities(sources, parsed, claims_by_source, method_order)
    graph = _build_graph_view(sources, claims, parsed, method_order, bases)

    counts = {
        "methods": len(dataset.methods),
        "entities": len(entities),
        "sources": len(sources),
        "dated_sources": len(dated_sources),
        "quarter_dated_sources": len(quarter_sources),
        "year_only_sources": len(year_only_sources),
        "undated_sources": len(undated_sources),
        "claims": len(claims),
        "dated_claims": sum(
            1 for claim in claims if parsed[claim.source_id] is not None
        ),
        "undated_claims": sum(
            1 for claim in claims if parsed[claim.source_id] is None
        ),
        "source_method_edges": len(source_method_edges),
        "method_scenario_edges": len(method_scenario_edges),
        "scenarios": len(scenarios),
        "scenario_tags": sum(len(tags) for tags in tags_by_claim.values()),
        "tagged_claims": tagged_claim_count,
        "untagged_claims": len(untagged_claim_ids),
        "sources_without_claims": sum(
            1 for source in sources if not claims_by_source.get(source.id)
        ),
    }

    return {
        "meta": {
            "counts": counts,
            "date_range": date_range,
            "provisional_note": PROVISIONAL_NOTE,
            "scenario_rule_note": SCENARIO_RULE_NOTE,
            "entity_rule_note": ENTITY_RULE_NOTE,
            "max_tags_per_claim": MAX_TAGS_PER_CLAIM,
        },
        "labels": {
            "groups": GROUP_LABELS,
            "group_short": GROUP_SHORT,
            "group_order": list(GROUP_ORDER),
            "evidence": EVIDENCE_LABELS,
            "evidence_order": list(EVIDENCE_ORDER),
            "formats": FORMAT_LABELS,
            "format_order": list(FORMAT_ORDER),
            "quote_kind": QUOTE_KIND_LABELS,
        },
        "dimensions": {
            "group": {
                "label": "来源分组",
                "items": [
                    {
                        "value": group,
                        "label": GROUP_SHORT[group],
                        "long_label": GROUP_LABELS[group],
                        "source_count": group_source_counts.get(group, 0),
                        "claim_count": group_claim_counts.get(group, 0),
                    }
                    for group in GROUP_ORDER
                ],
            },
            "evidence": {
                "label": "证据等级",
                "items": [
                    {
                        "value": tier,
                        "label": EVIDENCE_LABELS[tier],
                        "source_count": evidence_source_counts.get(tier, 0),
                        "claim_count": evidence_claim_counts.get(tier, 0),
                    }
                    for tier in EVIDENCE_ORDER
                ],
            },
            "scenario": {
                "label": "临时场景",
                "untagged": {
                    "label": "未标记场景",
                    "claim_count": len(untagged_claim_ids),
                    "source_count": untagged_source_count,
                },
            },
        },
        "quarters": _build_quarters(dated_sources, parsed),
        "scenarios": scenarios,
        "methods": methods,
        "sources": source_records,
        "entities": entities,
        "graph": graph,
        "claims": claim_records,
        "edges": {
            "source_method": source_method_edges,
            "method_scenario": method_scenario_edges,
        },
        "dated_source_ids": [
            source.id for source in dated_sorted
        ],
        "quarter_source_ids": [source.id for source in quarter_sorted],
        "year_only_source_ids": [source.id for source in year_only_sorted],
        "undated_source_ids": [source.id for source in undated_sorted],
    }


def export_view_data(data_dir: str) -> dict:
    """Load the data directory and return the view dataset dict."""
    return build_view_data(load_dataset(data_dir))


def dump_view_data(view_data: dict) -> str:
    """Serialise a view dataset to compact UTF-8 JSON text."""
    return json.dumps(view_data, ensure_ascii=False, separators=(",", ":"))
