import os
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Set, Tuple

import yaml

from .loader import DatasetError, load_dataset
from .model import Claim, Dataset, QuoteKind, ValidationError

_YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

MIN_SOURCE_COUNT = 3


class CardStatus(str, Enum):
    DRAFT = "draft"
    TRIAL_BACKED = "trial-backed"


class EntryKind(str, Enum):
    STEP = "step"
    PROMPT = "prompt"
    TEMPLATE = "template"
    CHECK = "check"
    FAILURE_SIGNAL = "failure_signal"
    APPLIES_WHEN = "applies_when"
    LIMIT = "limit"


class ComparisonDimension(str, Enum):
    COMPLETION_JUDGE = "completion_judge"
    LOOP_MECHANISM = "loop_mechanism"
    VERIFICATION_SURFACE = "verification_surface"
    TARGET_FORM = "target_form"
    FAILURE_SIGNALS_COSTS = "failure_signals_costs"
    EVIDENCE_GRADE = "evidence_grade"


@dataclass(frozen=True)
class CardEntry:
    id: str
    claim_id: str
    kind: EntryKind
    text: str


@dataclass(frozen=True)
class SharedPoint:
    text: str
    claim_ids: Tuple[str, ...]


@dataclass(frozen=True)
class Comparison:
    dimension: ComparisonDimension
    text: str
    claim_ids: Tuple[str, ...]


@dataclass(frozen=True)
class NstackCandidate:
    target_path: str
    change: str
    snippet: str
    verification: str


@dataclass(frozen=True)
class MethodCard:
    schema_version: int
    method_id: str
    status: CardStatus
    nstack_candidate: NstackCandidate
    entries: Tuple[CardEntry, ...]
    shared_points: Tuple[SharedPoint, ...]
    comparisons: Tuple[Comparison, ...]
    source_ids: Tuple[str, ...]
    path: str


class CardsError(Exception):
    def __init__(self, errors: Tuple[ValidationError, ...]):
        self.errors = tuple(errors)
        super().__init__("\n".join(str(error) for error in self.errors))


_CARD_FIELDS = ("schema_version", "method_id", "status", "nstack_candidate", "entries", "shared_points", "comparisons")
_NSTACK_FIELDS = ("target_path", "change", "snippet", "verification")
_ENTRY_FIELDS = ("id", "claim_id", "kind", "text")
_SHARED_POINT_FIELDS = ("text", "claim_ids")
_COMPARISON_FIELDS = ("dimension", "text", "claim_ids")


def _required(value, path, kind, record_id, field, errors):
    if isinstance(value, str) and value.strip():
        return value.strip()
    errors.append(ValidationError(path, kind, record_id, field, "必填字段，必须是非空字符串"))
    return None


def _enum(value, enum_class, path, kind, record_id, field, errors):
    allowed = tuple(member.value for member in enum_class)
    if not isinstance(value, str) or value not in allowed:
        errors.append(ValidationError(path, kind, record_id, field, f"无效值，允许: {', '.join(allowed)}"))
        return None
    return enum_class(value)


def _unknown_fields(raw, known_fields, path, kind, record_id, errors, prefix=""):
    for key in raw:
        if key not in known_fields:
            errors.append(ValidationError(path, kind, record_id, f"{prefix}{key}", "未知字段"))


def _resolve_claim(claim_id, claims, method_id, path, kind, record_id, field, errors):
    claim = claims.get(claim_id)
    if claim is None:
        errors.append(ValidationError(path, kind, record_id, field, f"引用的 claim 不存在: {claim_id}"))
        return None
    if method_id is not None and claim.method_id != method_id:
        errors.append(ValidationError(path, kind, record_id, field, f"claim {claim_id} 属于其他方法 {claim.method_id}"))
        return None
    if claim.quote_kind is not QuoteKind.DIRECT:
        errors.append(ValidationError(path, kind, record_id, field, f"claim {claim_id} 的 quote_kind 不是 direct"))
        return None
    if not isinstance(claim.quote, str) or not claim.quote.strip():
        errors.append(ValidationError(path, kind, record_id, field, f"claim {claim_id} 的 quote 为空"))
        return None
    if not isinstance(claim.locator, str) or not claim.locator.strip():
        errors.append(ValidationError(path, kind, record_id, field, f"claim {claim_id} 的 locator 为空"))
        return None
    return claim


def _validate_claim_ids(value, path, kind, record_id, claims, method_id, source_ids, errors):
    if not isinstance(value, list) or not value:
        errors.append(ValidationError(path, kind, record_id, "claim_ids", "必须是非空列表"))
        return None
    claim_ids = []
    seen = set()
    for item in value:
        if not isinstance(item, str) or not item.strip():
            errors.append(ValidationError(path, kind, record_id, "claim_ids", "claim_id 必须是非空字符串"))
            continue
        claim_id = item.strip()
        if claim_id in seen:
            errors.append(ValidationError(path, kind, record_id, "claim_ids", f"claim_id 重复: {claim_id}"))
            continue
        seen.add(claim_id)
        claim = _resolve_claim(claim_id, claims, method_id, path, kind, record_id, "claim_ids", errors)
        if claim is not None:
            source_ids.add(claim.source_id)
            claim_ids.append(claim_id)
    return claim_ids


def _validate_nstack_candidate(raw, path, record_id, errors):
    if not isinstance(raw, dict):
        errors.append(ValidationError(path, "method_card", record_id, "nstack_candidate", "必填字段，必须是一个键值映射"))
        return None
    _unknown_fields(raw, _NSTACK_FIELDS, path, "method_card", record_id, errors, prefix="nstack_candidate.")
    values = {}
    for field in _NSTACK_FIELDS:
        values[field] = _required(raw.get(field), path, "method_card", record_id, f"nstack_candidate.{field}", errors)
    if any(value is None for value in values.values()):
        return None
    return NstackCandidate(**values)


def _validate_entry(raw, index, path, claims, method_id, seen_ids, source_ids, errors):
    entry_id = raw.get("id") if isinstance(raw, dict) else None
    entry_id = entry_id.strip() if isinstance(entry_id, str) and entry_id.strip() else None
    record_id = entry_id or f"<entry {index}>"
    if not isinstance(raw, dict):
        errors.append(ValidationError(path, "entry", record_id, "<record>", "记录必须是键值映射"))
        return None
    _unknown_fields(raw, _ENTRY_FIELDS, path, "entry", record_id, errors)
    value_id = _required(raw.get("id"), path, "entry", record_id, "id", errors)
    claim_id = _required(raw.get("claim_id"), path, "entry", record_id, "claim_id", errors)
    kind = _enum(raw.get("kind"), EntryKind, path, "entry", record_id, "kind", errors)
    text = _required(raw.get("text"), path, "entry", record_id, "text", errors)
    claim = None
    if claim_id is not None:
        claim = _resolve_claim(claim_id, claims, method_id, path, "entry", record_id, "claim_id", errors)
        if claim is not None:
            source_ids.add(claim.source_id)
    if value_id is not None:
        if value_id in seen_ids:
            errors.append(ValidationError(path, "entry", value_id, "id", "id 重复"))
        else:
            seen_ids.add(value_id)
    if value_id is None or claim is None or kind is None or text is None:
        return None
    return CardEntry(value_id, claim_id, kind, text)


def _validate_shared_point(raw, index, path, claims, method_id, source_ids, errors):
    record_id = f"<shared_point {index}>"
    if not isinstance(raw, dict):
        errors.append(ValidationError(path, "shared_point", record_id, "<record>", "记录必须是键值映射"))
        return None
    _unknown_fields(raw, _SHARED_POINT_FIELDS, path, "shared_point", record_id, errors)
    text = _required(raw.get("text"), path, "shared_point", record_id, "text", errors)
    claim_ids = _validate_claim_ids(raw.get("claim_ids"), path, "shared_point", record_id, claims, method_id, source_ids, errors)
    if text is None or claim_ids is None:
        return None
    return SharedPoint(text, tuple(claim_ids))


def _validate_comparison(raw, index, path, claims, method_id, source_ids, errors):
    record_id = f"<comparison {index}>"
    if not isinstance(raw, dict):
        errors.append(ValidationError(path, "comparison", record_id, "<record>", "记录必须是键值映射"))
        return None
    _unknown_fields(raw, _COMPARISON_FIELDS, path, "comparison", record_id, errors)
    dimension = _enum(raw.get("dimension"), ComparisonDimension, path, "comparison", record_id, "dimension", errors)
    text = _required(raw.get("text"), path, "comparison", record_id, "text", errors)
    claim_ids = _validate_claim_ids(raw.get("claim_ids"), path, "comparison", record_id, claims, method_id, source_ids, errors)
    if dimension is None or text is None or claim_ids is None:
        return None
    return Comparison(dimension, text, tuple(claim_ids))


def _nonempty_list(raw, field, path, record_id, errors):
    value = raw.get(field)
    if not isinstance(value, list) or not value:
        errors.append(ValidationError(path, "method_card", record_id, field, "必须是非空列表"))
        return None
    return value


def _validate_card(raw, path, methods, claims, seen_methods, errors):
    method_id_value = raw.get("method_id")
    method_id = method_id_value.strip() if isinstance(method_id_value, str) and method_id_value.strip() else None
    record_id = method_id or "<card>"
    start_errors = len(errors)
    _unknown_fields(raw, _CARD_FIELDS, path, "method_card", record_id, errors)
    version = raw.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int) or version != 1:
        errors.append(ValidationError(path, "method_card", record_id, "schema_version", "必须为整数 1"))
    _required(method_id_value, path, "method_card", record_id, "method_id", errors)
    method_known = method_id is not None and method_id in methods
    if method_id is not None and not method_known:
        errors.append(ValidationError(path, "method_card", record_id, "method_id", "引用的方法不存在"))
    if method_id is not None:
        first_path = seen_methods.get(method_id)
        if first_path is not None:
            errors.append(ValidationError(path, "method_card", record_id, "method_id", f"方法卡重复，首次出现在 {first_path}"))
        else:
            seen_methods[method_id] = path
    status = _enum(raw.get("status"), CardStatus, path, "method_card", record_id, "status", errors)
    nstack_candidate = _validate_nstack_candidate(raw.get("nstack_candidate"), path, record_id, errors)
    check_method_id = method_id if method_known else None
    source_ids: Set[str] = set()
    entries = []
    raw_entries = _nonempty_list(raw, "entries", path, record_id, errors)
    if raw_entries is not None:
        seen_entry_ids: Set[str] = set()
        for index, item in enumerate(raw_entries, 1):
            entry = _validate_entry(item, index, path, claims, check_method_id, seen_entry_ids, source_ids, errors)
            if entry is not None:
                entries.append(entry)
    shared_points = []
    raw_shared_points = _nonempty_list(raw, "shared_points", path, record_id, errors)
    if raw_shared_points is not None:
        for index, item in enumerate(raw_shared_points, 1):
            point = _validate_shared_point(item, index, path, claims, check_method_id, source_ids, errors)
            if point is not None:
                shared_points.append(point)
    comparisons = []
    raw_comparisons = _nonempty_list(raw, "comparisons", path, record_id, errors)
    if raw_comparisons is not None:
        for index, item in enumerate(raw_comparisons, 1):
            comparison = _validate_comparison(item, index, path, claims, check_method_id, source_ids, errors)
            if comparison is not None:
                comparisons.append(comparison)
    if len(source_ids) < MIN_SOURCE_COUNT:
        errors.append(
            ValidationError(
                path,
                "method_card",
                record_id,
                "source_ids",
                f"不同来源数不足：至少需要 {MIN_SOURCE_COUNT} 个，实际 {len(source_ids)} 个",
            )
        )
    if len(errors) != start_errors:
        return None
    return MethodCard(
        schema_version=version,
        method_id=method_id,
        status=status,
        nstack_candidate=nstack_candidate,
        entries=tuple(entries),
        shared_points=tuple(shared_points),
        comparisons=tuple(comparisons),
        source_ids=tuple(sorted(source_ids)),
        path=path,
    )


def _yaml_files(kind_dir):
    if not os.path.isdir(kind_dir):
        return []
    paths = [os.path.join(kind_dir, name) for name in os.listdir(kind_dir) if name.endswith(".yaml")]
    return sorted(path for path in paths if os.path.isfile(path))


def _load_card_file(path, errors):
    try:
        with open(path, encoding="utf-8") as handle:
            data = yaml.load(handle, Loader=_YAML_LOADER)
    except OSError as exc:
        errors.append(ValidationError(path, "file", "-", "<file>", f"文件读取失败: {exc}"))
        return None
    except UnicodeError as exc:
        errors.append(ValidationError(path, "file", "-", "<file>", f"文件编码错误: {exc}"))
        return None
    except yaml.YAMLError as exc:
        errors.append(ValidationError(path, "file", "-", "<file>", f"YAML 解析失败: {exc}"))
        return None
    if not isinstance(data, dict):
        errors.append(ValidationError(path, "method_card", "<card>", "<root>", "顶层必须是键值映射"))
        return None
    return data


def validate_cards(dataset: Dataset, cards_dir: str) -> Tuple[MethodCard, ...]:
    errors: List[ValidationError] = []
    methods = {method.id for method in dataset.methods}
    claims = {claim.id: claim for claim in dataset.claims}
    seen_methods: Dict[str, str] = {}
    cards: List[MethodCard] = []
    for path in _yaml_files(cards_dir):
        raw = _load_card_file(path, errors)
        if raw is None:
            continue
        card = _validate_card(raw, path, methods, claims, seen_methods, errors)
        if card is not None:
            cards.append(card)
    if errors:
        raise CardsError(tuple(errors))
    return tuple(cards)


def load_cards(data_dir: str) -> Tuple[MethodCard, ...]:
    try:
        dataset = load_dataset(data_dir)
    except DatasetError as error:
        raise CardsError(error.errors) from error
    return validate_cards(dataset, os.path.join(data_dir, "method_cards"))
