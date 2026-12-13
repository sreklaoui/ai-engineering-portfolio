"""Use cases. Each one is a single entry point that an inbound adapter (CLI, HTTP) calls."""

from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass

from ..domain.fields import FIELDS, FIELDS_BY_KEY
from ..domain.grounding import Grounder
from ..domain.model import Extraction, ExtractionUsage, LabelledContract
from ..domain.scoring import Counts, judge_field, summarise_health
from .ports import Clock, Extractor, GoldSetRepository, ReportStore
from .report import DocumentResult, EvalReport


class UnknownContract(LookupError):
    pass


class LiveModeDisabled(RuntimeError):
    """Raised when a live run is asked for but no model provider is configured."""


@dataclass(frozen=True)
class RunEvaluationCommand:
    extractor: Extractor
    contract_ids: tuple[str, ...] | None = None  # None = the whole gold set
    field_keys: tuple[str, ...] | None = None  # None = all fields
    mode: str = "batch"
    concurrency: int = 4
    persist: bool = True


class RunEvaluation:
    """Extract every selected contract, judge each field against gold, and build a report."""

    def __init__(self, gold: GoldSetRepository, reports: ReportStore, clock: Clock) -> None:
        self._gold = gold
        self._reports = reports
        self._clock = clock

    def _select(self, ids: tuple[str, ...] | None) -> list[LabelledContract]:
        if ids is None:
            return self._gold.list()
        selected = []
        for cid in ids:
            item = self._gold.get(cid)
            if item is None:
                raise UnknownContract(cid)
            selected.append(item)
        return selected

    async def __call__(self, cmd: RunEvaluationCommand) -> EvalReport:
        items = self._select(cmd.contract_ids)
        fields = (
            FIELDS
            if cmd.field_keys is None
            else tuple(FIELDS_BY_KEY[k] for k in cmd.field_keys)
        )
        semaphore = asyncio.Semaphore(max(1, cmd.concurrency))

        async def run_one(item: LabelledContract) -> DocumentResult:
            async with semaphore:
                try:
                    extraction = await cmd.extractor.extract(item.contract, fields)
                except Exception as exc:  # noqa: BLE001 - one bad document must not sink the run
                    extraction = Extraction(
                        contract_id=item.contract.id,
                        fields={},
                        usage=ExtractionUsage(latency_s=0.0),
                        schema_valid_first_try=False,
                        error=f"{type(exc).__name__}: {exc}",
                    )
            grounder = Grounder(item.contract.text)
            judgements = [
                judge_field(extraction.fields.get(f.key), item.gold[f.key], grounder)
                for f in fields
            ]
            return DocumentResult(extraction=extraction, judgements=judgements)

        documents = await asyncio.gather(*(run_one(i) for i in items))

        per_field = {f.key: Counts() for f in fields}
        overall = Counts()
        for doc in documents:
            for j in doc.judgements:
                per_field[j.field] = per_field[j.field].add(j.outcome)
                overall = overall.add(j.outcome)

        created_at = self._clock.now_iso()
        fingerprint = hashlib.sha1(
            f"{created_at}|{cmd.extractor.name}|{cmd.extractor.model}|{len(items)}".encode()
        ).hexdigest()[:8]
        report = EvalReport(
            run_id=f"{created_at[:10]}-{cmd.extractor.name}-{fingerprint}",
            created_at=created_at,
            extractor=cmd.extractor.name,
            model=cmd.extractor.model,
            gold_set_version=self._gold.version,
            mode=cmd.mode,
            per_field=per_field,
            overall=overall,
            health=summarise_health(
                [d.extraction for d in documents], [d.judgements for d in documents]
            ),
            documents=list(documents),
        )
        if cmd.persist:
            self._reports.save(report)
        return report


class ListReports:
    def __init__(self, reports: ReportStore) -> None:
        self._reports = reports

    def __call__(self) -> list[dict]:
        return self._reports.list()


class GetReport:
    def __init__(self, reports: ReportStore) -> None:
        self._reports = reports

    def __call__(self, run_id: str) -> dict | None:
        return self._reports.get(run_id)


class DescribeGoldSet:
    """What the website's Data tab shows: which contracts, which fields, how often present."""

    def __init__(self, gold: GoldSetRepository) -> None:
        self._gold = gold

    def __call__(self) -> dict:
        items = self._gold.list()
        return {
            "version": self._gold.version,
            "contracts": [
                {
                    "id": i.contract.id,
                    "title": i.contract.title,
                    "chars": len(i.contract.text),
                    "fields_present": [k for k, g in i.gold.items() if g.present],
                }
                for i in items
            ],
            "fields": [
                {
                    "key": f.key,
                    "label": f.label,
                    "kind": f.kind,
                    "definition": f.definition,
                    "present_in": sum(1 for i in items if i.gold[f.key].present),
                }
                for f in FIELDS
            ],
        }


class GetContract:
    def __init__(self, gold: GoldSetRepository) -> None:
        self._gold = gold

    def __call__(self, contract_id: str) -> dict:
        item = self._gold.get(contract_id)
        if item is None:
            raise UnknownContract(contract_id)
        return {
            "id": item.contract.id,
            "title": item.contract.title,
            "text": item.contract.text,
            "gold": {
                k: [{"start": s.start, "end": s.end} for s in g.spans] for k, g in item.gold.items()
            },
        }
