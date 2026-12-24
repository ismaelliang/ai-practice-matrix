import datetime
import os
from typing import List, Tuple
from urllib.parse import urlparse

import yaml

from .model import (
    Claim,
    Dataset,
    Evidence,
    Method,
    QuoteKind,
    Source,
    SourceFormat,
    SourceGroup,
    ValidationError,
)


_YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class DatasetError(Exception):
    def __init__(self, errors: Tuple[ValidationError, ...]):
        self.errors = tuple(errors)
        super().__init__("\n".join(str(error) for error in self.errors))


_METHOD_FIELDS = ("id", "problem", "method")
_SOURCE_FIELDS = ("id", "group", "org", "author", "title", "url", "format", "evidence", "published", "accessed", "note")
_CLAIM_FIELDS = ("id", "source_id", "method_id", "quote", "quote_kind", "translation", "locator", "meaning", "applies_when", "limits")


def _id_value(raw):
    value = raw.get("id")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _record_id(raw, index):
    return _id_value(raw) or f"<record {index}>"


def _required(value, path, kind, record_id, field, errors):
    if isinstance(value, str) and value.strip():
        return value.strip()
    errors.append(ValidationError(path, kind, record_id, field, "必填字段，必须是非空字符串"))
    return None


def _optional(value, path, kind, record_id, field, errors):
    if value is None:
        return None
    if not isinstance(value, str):
        errors.append(ValidationError(path, kind, record_id, field, "必须是字符串"))
        return None
    return value.strip() or None


def _enum(value, enum_class, path, kind, record_id, field, errors):
    allowed = tuple(member.value for member in enum_class)
    if not isinstance(value, str) or value not in allowed:
        errors.append(ValidationError(path, kind, record_id, field, f"无效值，允许: {', '.join(allowed)}"))
        return None
    return enum_class(value)


def _url(value, path, kind, record_id, errors):
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        errors.append(ValidationError(path, kind, record_id, "url", "必须是 http 或 https 链接"))
        return None
    return value


def _date(value, path, kind, record_id, field, allow_year, errors):
    pattern = "YYYY-MM-DD 或 YYYY" if allow_year else "YYYY-MM-DD"
    if isinstance(value, datetime.datetime):
        text = None
    elif isinstance(value, datetime.date):
        return value.isoformat()
    elif isinstance(value, int):
        text = str(value)
    elif isinstance(value, str):
        text = value
    else:
        text = None
    if text is None:
        errors.append(ValidationError(path, kind, record_id, field, f"日期格式应为 {pattern}"))
        return None
    if allow_year and len(text) == 4 and text.isdigit():
        return text
    try:
        datetime.date.fromisoformat(text)
        return text
    except ValueError:
        errors.append(ValidationError(path, kind, record_id, field, f"日期格式应为 {pattern}"))
        return None


def _locator(value, quote_kind, path, record_id, errors):
    if isinstance(value, str):
        if not value.strip():
            if quote_kind is QuoteKind.DIRECT:
                errors.append(ValidationError(path, "claim", record_id, "locator", "引用方式为 direct 时 locator 必填"))
            return None
        return value.strip()
    if value is None:
        if quote_kind is QuoteKind.DIRECT:
            errors.append(ValidationError(path, "claim", record_id, "locator", "引用方式为 direct 时 locator 必填"))
        return None
    errors.append(ValidationError(path, "claim", record_id, "locator", "必须是字符串"))
    return None


def _unknown_fields(raw, known_fields, path, kind, record_id, errors):
    for key in raw:
        if key not in known_fields:
            errors.append(ValidationError(path, kind, record_id, str(key), "未知字段"))


def _validate_method(raw, path, index, errors, declared_sources, declared_methods):
    record_id = _record_id(raw, index)
    _unknown_fields(raw, _METHOD_FIELDS, path, "method", record_id, errors)
    values = {}
    for field in _METHOD_FIELDS:
        values[field] = _required(raw.get(field), path, "method", record_id, field, errors)
    if values["id"] is None or values["problem"] is None or values["method"] is None:
        return None
    return Method(values["id"], values["problem"], values["method"])


def _validate_source(raw, path, index, errors, declared_sources, declared_methods):
    record_id = _record_id(raw, index)
    _unknown_fields(raw, _SOURCE_FIELDS, path, "source", record_id, errors)
    values = {}
    for field in ("id", "org", "title"):
        values[field] = _required(raw.get(field), path, "source", record_id, field, errors)
    values["group"] = _enum(raw.get("group"), SourceGroup, path, "source", record_id, "group", errors)
    values["format"] = _enum(raw.get("format"), SourceFormat, path, "source", record_id, "format", errors)
    values["evidence"] = _enum(raw.get("evidence"), Evidence, path, "source", record_id, "evidence", errors)
    url = _required(raw.get("url"), path, "source", record_id, "url", errors)
    values["url"] = _url(url, path, "source", record_id, errors) if url is not None else None
    values["author"] = _optional(raw.get("author"), path, "source", record_id, "author", errors)
    published = raw.get("published")
    if isinstance(published, str) and not published.strip():
        published = None
    values["published"] = _date(published, path, "source", record_id, "published", True, errors) if published is not None else None
    values["accessed"] = _date(raw.get("accessed"), path, "source", record_id, "accessed", False, errors)
    values["note"] = _optional(raw.get("note"), path, "source", record_id, "note", errors)
    if any(values[field] is None for field in ("id", "org", "title", "group", "format", "evidence", "url", "accessed")):
        return None
    return Source(
        values["id"], values["group"], values["org"], values["author"], values["title"],
        values["url"], values["format"], values["evidence"], values["published"],
        values["accessed"], values["note"],
    )


def _validate_claim(raw, path, index, errors, declared_sources, declared_methods):
    record_id = _record_id(raw, index)
    _unknown_fields(raw, _CLAIM_FIELDS, path, "claim", record_id, errors)
    values = {}
    for field in ("id", "source_id", "method_id", "quote", "meaning", "applies_when", "limits"):
        values[field] = _required(raw.get(field), path, "claim", record_id, field, errors)
    values["quote_kind"] = _enum(raw.get("quote_kind"), QuoteKind, path, "claim", record_id, "quote_kind", errors)
    values["translation"] = _optional(raw.get("translation"), path, "claim", record_id, "translation", errors)
    values["locator"] = _locator(raw.get("locator"), values["quote_kind"], path, record_id, errors)
    for field, declared in (("source_id", declared_sources), ("method_id", declared_methods)):
        ref_value = values[field]
        if ref_value is not None and ref_value not in declared:
            label = "来源" if field == "source_id" else "方法"
            errors.append(ValidationError(path, "claim", record_id, field, f"引用的{label}不存在"))
            values[field] = None
    if any(values[field] is None for field in ("id", "source_id", "method_id", "quote", "quote_kind", "meaning", "applies_when", "limits")):
        return None
    return Claim(
        values["id"], values["source_id"], values["method_id"], values["quote"],
        values["quote_kind"], values["translation"], values["locator"],
        values["meaning"], values["applies_when"], values["limits"],
    )


_VALIDATORS = {"method": _validate_method, "source": _validate_source, "claim": _validate_claim}


def _iter_records(path, kind, errors):
    try:
        with open(path, encoding="utf-8") as handle:
            data = yaml.load(handle, Loader=_YAML_LOADER)
    except OSError as exc:
        errors.append(ValidationError(path, "file", "-", "<file>", f"文件读取失败: {exc}"))
        return
    except UnicodeError as exc:
        errors.append(ValidationError(path, "file", "-", "<file>", f"文件编码错误: {exc}"))
        return
    except yaml.YAMLError as exc:
        errors.append(ValidationError(path, "file", "-", "<file>", f"YAML 解析失败: {exc}"))
        return
    if data is None:
        return
    if not isinstance(data, list):
        errors.append(ValidationError(path, "file", "-", "<root>", "顶层必须是列表"))
        return
    for index, item in enumerate(data, 1):
        if not isinstance(item, dict):
            errors.append(ValidationError(path, kind, f"<record {index}>", "<record>", "记录必须是键值映射"))
            continue
        yield index, item


def _load_files(paths, kind, errors, declared_sources=None, declared_methods=None):
    records = []
    seen = {}
    validator = _VALIDATORS[kind]
    for path in paths:
        for index, raw in _iter_records(path, kind, errors):
            record = validator(raw, path, index, errors, declared_sources, declared_methods)
            if record is not None:
                records.append(record)
            declared_id = _id_value(raw)
            if declared_id is None:
                continue
            first_path = seen.get(declared_id)
            if first_path is None:
                seen[declared_id] = path
            else:
                errors.append(ValidationError(path, kind, declared_id, "id", f"id 重复，首次出现在 {first_path}"))
    return records, seen


def _yaml_files(kind_dir):
    if not os.path.isdir(kind_dir):
        return []
    paths = [os.path.join(kind_dir, name) for name in os.listdir(kind_dir) if name.endswith(".yaml")]
    return sorted(path for path in paths if os.path.isfile(path))


def load_dataset(data_dir: str) -> Dataset:
    if not os.path.isdir(data_dir):
        raise DatasetError((ValidationError(data_dir, "file", "-", "<data>", "数据目录不存在或不是目录"),))
    errors: List[ValidationError] = []
    methods_path = os.path.join(data_dir, "methods.yaml")
    if os.path.isfile(methods_path):
        method_files = [methods_path]
    else:
        method_files = []
        errors.append(ValidationError(methods_path, "file", "-", "<file>", "缺少 methods.yaml"))
    methods, declared_methods = _load_files(method_files, "method", errors)
    sources, declared_sources = _load_files(_yaml_files(os.path.join(data_dir, "sources")), "source", errors)
    claims, _ = _load_files(_yaml_files(os.path.join(data_dir, "claims")), "claim", errors, declared_sources, declared_methods)
    if errors:
        raise DatasetError(tuple(errors))
    return Dataset(tuple(methods), tuple(sources), tuple(claims))
