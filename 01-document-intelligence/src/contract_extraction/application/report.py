"""The eval report: the one document every inbound adapter and the website read."""

from __future__ import annotations

from dataclasses import dataclass

from ..domain.fields import FIELDS
from ..domain.model import Extraction, FieldJudgement
from ..domain.scoring import Counts, Health

REPORT_SCHEMA_VERSION = 1


def _r(x: float | None, digits: int = 4) -> float | None:
    return None if x is None else round(x, digits)


def _counts_dict(c: Counts) -> dict:
    return {
        "tp": c.tp,
        "fp": c.fp,
        "fn": c.fn,
        "tn": c.tn,
        "precision": _r(c.precision),
        "recall": _r(c.recall),
        "f1": _r(c.f1),
    }


@dataclass(frozen=True)
class DocumentResult:
    extraction: Extraction
    judgements: list[FieldJudgement]


@dataclass(frozen=True)
class EvalReport:
    run_id: str
    created_at: str
    extractor: str
    model: str | None
    gold_set_version: str
    mode: str  # "batch" (precomputed, full gold set) or "live" (a few contracts from the website)
    per_field: dict[str, Counts]
    overall: Counts
    health: Health
    documents: list[DocumentResult]

    def summary(self) -> dict:
        return {
            "run_id": self.run_id,
            "created_at": self.created_at,
            "extractor": self.extractor,
            "model": self.model,
            "mode": self.mode,
            "documents": self.health.documents,
            "overall": _counts_dict(self.overall),
            "cost_per_document_usd": _r(self.health.cost_per_document_usd, 6),
            "latency_p95_s": _r(self.health.latency_p95_s, 3),
        }

    def to_dict(self) -> dict:
        h = self.health
        return {
            "schema_version": REPORT_SCHEMA_VERSION,
            **self.summary(),
            "gold_set_version": self.gold_set_version,
            "fields": [
                {"key": f.key, "label": f.label, "kind": f.kind, **_counts_dict(self.per_field[f.key])}
                for f in FIELDS
                if f.key in self.per_field
            ],
            "health": {
                "documents": h.documents,
                "errors": h.errors,
                "error_rate": _r(h.error_rate),
                "schema_valid_first_try_rate": _r(h.schema_valid_first_try_rate),
                "quotes_total": h.quotes_total,
                "quotes_ungrounded": h.quotes_ungrounded,
                "ungrounded_quote_rate": _r(h.ungrounded_quote_rate),
                "cost_usd_total": _r(h.cost_usd_total, 6),
                "cost_per_document_usd": _r(h.cost_per_document_usd, 6),
                "latency_p50_s": _r(h.latency_p50_s, 3),
                "latency_p95_s": _r(h.latency_p95_s, 3),
            },
            "documents": [
                {
                    "contract_id": d.extraction.contract_id,
                    "error": d.extraction.error,
                    "schema_valid_first_try": d.extraction.schema_valid_first_try,
                    "latency_s": _r(d.extraction.usage.latency_s, 3),
                    "cost_usd": _r(d.extraction.usage.cost_usd, 6),
                    "fields": [
                        {
                            "field": j.field,
                            "outcome": j.outcome.value,
                            "gold_present": j.gold_present,
                            "predicted_present": j.predicted_present,
                            "value": j.value,
                            "quotes": [
                                {
                                    "text": q.quote,
                                    "grounded": q.grounded,
                                    "start": q.span.start if q.span else None,
                                    "end": q.span.end if q.span else None,
                                }
                                for q in j.quotes
                            ],
                        }
                        for j in d.judgements
                    ],
                }
                for d in self.documents
            ],
        }
