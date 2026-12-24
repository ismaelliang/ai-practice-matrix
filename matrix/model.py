from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple


class SourceGroup(str, Enum):
    AI_VENDOR = "ai-vendor"
    KOL = "kol"
    GLOBAL_COMPANY = "global-company"
    CHINA_COMPANY = "china-company"


class Evidence(str, Enum):
    FIRST_PARTY = "first-party"
    COMPANY_OFFICIAL = "company-official"
    PRODUCT = "product"
    SECONDARY = "secondary"


class SourceFormat(str, Enum):
    ARTICLE = "article"
    VIDEO = "video"
    TALK = "talk"
    REPO = "repo"
    DOCS = "docs"
    PDF = "pdf"


class QuoteKind(str, Enum):
    DIRECT = "direct"
    PARAPHRASE = "paraphrase"


@dataclass(frozen=True)
class Method:
    id: str
    problem: str
    method: str


@dataclass(frozen=True)
class Source:
    id: str
    group: SourceGroup
    org: str
    author: Optional[str]
    title: str
    url: str
    format: SourceFormat
    evidence: Evidence
    published: Optional[str]
    accessed: str
    note: Optional[str]


@dataclass(frozen=True)
class Claim:
    id: str
    source_id: str
    method_id: str
    quote: str
    quote_kind: QuoteKind
    translation: Optional[str]
    locator: Optional[str]
    meaning: str
    applies_when: str
    limits: str


@dataclass(frozen=True)
class Dataset:
    methods: Tuple[Method, ...]
    sources: Tuple[Source, ...]
    claims: Tuple[Claim, ...]


@dataclass(frozen=True)
class ValidationError:
    path: str
    kind: str
    record_id: str
    field: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.kind}[{self.record_id}].{self.field}: {self.message}"
