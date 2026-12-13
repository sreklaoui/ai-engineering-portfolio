"""Core entities of contract field extraction.

Pure Python only: this module must never import from application, adapters or any
third-party package. The architecture tests enforce it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


@dataclass(frozen=True)
class Span:
    """A half-open character range [start, end) inside a contract's text."""

    start: int
    end: int

    def __post_init__(self) -> None:
        if self.start < 0 or self.end < self.start:
            raise ValueError(f"invalid span [{self.start}, {self.end})")

    @property
    def length(self) -> int:
        return self.end - self.start

    def overlap(self, other: Span) -> int:
        return max(0, min(self.end, other.end) - max(self.start, other.start))


@dataclass(frozen=True)
class FieldSpec:
    """A field we ask the extractor for, with the definition lawyers used to label it."""

    key: str
    label: str
    definition: str
    kind: str  # "entity" (short value) or "clause" (a provision of the contract)


@dataclass(frozen=True)
class Contract:
    id: str
    title: str
    text: str


@dataclass(frozen=True)
class GoldField:
    """What the CUAD annotators marked for one field of one contract."""

    field: str
    spans: tuple[Span, ...]

    @property
    def present(self) -> bool:
        return bool(self.spans)


@dataclass(frozen=True)
class LabelledContract:
    contract: Contract
    gold: dict[str, GoldField]


@dataclass(frozen=True)
class ExtractedField:
    """One field as returned by an extractor, before it is checked against the text."""

    field: str
    present: bool
    quotes: tuple[str, ...] = ()
    value: str | None = None


@dataclass(frozen=True)
class ExtractionUsage:
    latency_s: float
    cost_usd: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True)
class Extraction:
    """The result of running one extractor over one contract."""

    contract_id: str
    fields: dict[str, ExtractedField]
    usage: ExtractionUsage
    schema_valid_first_try: bool = True
    error: str | None = None


class Outcome(str, Enum):
    TP = "tp"  # found, and the quote lands on what the lawyers marked
    FP = "fp"  # claimed present, but the lawyers marked nothing for this field
    FN = "fn"  # in the contract, missed (or found in the wrong place)
    TN = "tn"  # absent, and the extractor said so
    FP_FN = "fp_fn"  # present in both, but the quote points somewhere else: costs one of each


@dataclass(frozen=True)
class QuoteCheck:
    quote: str
    span: Span | None  # None means the quote does not exist in the contract

    @property
    def grounded(self) -> bool:
        return self.span is not None


@dataclass(frozen=True)
class FieldJudgement:
    field: str
    gold_present: bool
    predicted_present: bool
    outcome: Outcome
    quotes: tuple[QuoteCheck, ...] = field(default_factory=tuple)
    value: str | None = None
