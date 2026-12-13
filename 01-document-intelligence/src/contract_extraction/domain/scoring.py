"""How a prediction is judged against the lawyers' labels, and how judgements add up.

Unit of evaluation: one (contract, field) pair.

- A predicted field is *correct* when at least one of its grounded quotes has at least
  ``MIN_INSIDE_GOLD`` of its characters inside the spans the annotators marked. That rewards
  pointing at the right clause, and punishes quoting half the contract to be safe.
- Precision is over pairs the extractor called present; recall is over pairs the lawyers
  marked present. A present-in-both pair with the quote in the wrong place costs a false
  positive *and* a false negative, because the reviewer would be sent to the wrong clause.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median

from .grounding import Grounder
from .model import (
    ExtractedField,
    Extraction,
    FieldJudgement,
    GoldField,
    Outcome,
    QuoteCheck,
    Span,
)

MIN_INSIDE_GOLD = 0.5


def _inside_fraction(span: Span, gold: tuple[Span, ...]) -> float:
    if span.length == 0:
        return 0.0
    covered = sum(span.overlap(g) for g in gold)
    return min(1.0, covered / span.length)


def judge_field(
    predicted: ExtractedField | None, gold: GoldField, grounder: Grounder
) -> FieldJudgement:
    predicted_present = bool(predicted and predicted.present)
    checks: list[QuoteCheck] = []
    hit = False
    for quote in predicted.quotes if predicted else ():
        occurrences = grounder.locate_all(quote)
        on_gold = [s for s in occurrences if _inside_fraction(s, gold.spans) >= MIN_INSIDE_GOLD]
        hit = hit or bool(on_gold)
        # Report the occurrence that counted, so the UI highlights the right place.
        shown = on_gold[0] if on_gold else (occurrences[0] if occurrences else None)
        checks.append(QuoteCheck(quote=quote, span=shown))

    if predicted_present and gold.present:
        outcome = Outcome.TP if hit else Outcome.FP_FN
    elif predicted_present:
        outcome = Outcome.FP
    elif gold.present:
        outcome = Outcome.FN
    else:
        outcome = Outcome.TN

    return FieldJudgement(
        field=gold.field,
        gold_present=gold.present,
        predicted_present=predicted_present,
        outcome=outcome,
        quotes=tuple(checks),
        value=predicted.value if predicted else None,
    )


@dataclass(frozen=True)
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0

    def add(self, outcome: Outcome) -> Counts:
        tp, fp, fn, tn = self.tp, self.fp, self.fn, self.tn
        if outcome is Outcome.TP:
            tp += 1
        elif outcome is Outcome.FP:
            fp += 1
        elif outcome is Outcome.FN:
            fn += 1
        elif outcome is Outcome.TN:
            tn += 1
        else:
            fp += 1
            fn += 1
        return Counts(tp, fp, fn, tn)

    @property
    def precision(self) -> float | None:
        d = self.tp + self.fp
        return self.tp / d if d else None

    @property
    def recall(self) -> float | None:
        d = self.tp + self.fn
        return self.tp / d if d else None

    @property
    def f1(self) -> float | None:
        p, r = self.precision, self.recall
        if p is None or r is None or p + r == 0:
            return None if p is None or r is None else 0.0
        return 2 * p * r / (p + r)


def percentile(values: list[float], q: float) -> float | None:
    """Nearest-rank percentile; q in [0, 100]."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, -(-len(ordered) * q // 100))  # ceil without math import
    return ordered[int(rank) - 1]


@dataclass(frozen=True)
class Health:
    """The indicators that say whether the pipeline itself is behaving, separate from accuracy."""

    documents: int
    errors: int
    schema_valid_first_try_rate: float | None
    quotes_total: int
    quotes_ungrounded: int
    cost_usd_total: float | None
    latency_p50_s: float | None
    latency_p95_s: float | None

    @property
    def error_rate(self) -> float | None:
        return self.errors / self.documents if self.documents else None

    @property
    def ungrounded_quote_rate(self) -> float | None:
        return self.quotes_ungrounded / self.quotes_total if self.quotes_total else None

    @property
    def cost_per_document_usd(self) -> float | None:
        if self.cost_usd_total is None or not self.documents:
            return None
        return self.cost_usd_total / self.documents


def summarise_health(
    extractions: list[Extraction], judgements: list[list[FieldJudgement]]
) -> Health:
    latencies = [e.usage.latency_s for e in extractions if e.error is None]
    costs = [e.usage.cost_usd for e in extractions]
    ok = [e for e in extractions if e.error is None]
    quotes = [q for doc in judgements for j in doc for q in j.quotes]
    return Health(
        documents=len(extractions),
        errors=sum(1 for e in extractions if e.error is not None),
        schema_valid_first_try_rate=(
            sum(1 for e in ok if e.schema_valid_first_try) / len(ok) if ok else None
        ),
        quotes_total=len(quotes),
        quotes_ungrounded=sum(1 for q in quotes if not q.grounded),
        cost_usd_total=None if any(c is None for c in costs) else sum(c or 0.0 for c in costs),
        latency_p50_s=median(latencies) if latencies else None,
        latency_p95_s=percentile(latencies, 95),
    )
