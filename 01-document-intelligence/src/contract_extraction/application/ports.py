"""Ports: what the application needs from the outside world, stated in domain terms.

Adapters implement these. The application never knows whether an extractor is a regex
baseline, an LLM behind OpenRouter, or a test double.
"""

from __future__ import annotations

from typing import Protocol

from ..domain.model import Contract, Extraction, FieldSpec, LabelledContract
from .report import EvalReport


class Extractor(Protocol):
    """Driven port: turns a contract into extracted fields."""

    @property
    def name(self) -> str: ...

    @property
    def model(self) -> str | None: ...

    async def extract(self, contract: Contract, fields: tuple[FieldSpec, ...]) -> Extraction: ...


class GoldSetRepository(Protocol):
    """Driven port: the labelled contracts the eval runs against."""

    @property
    def version(self) -> str: ...

    def list(self) -> list[LabelledContract]: ...

    def get(self, contract_id: str) -> LabelledContract | None: ...


class ReportStore(Protocol):
    """Driven port: where finished eval runs are kept, as JSON-ready documents."""

    def save(self, report: EvalReport) -> None: ...

    def list(self) -> list[dict]: ...

    def get(self, run_id: str) -> dict | None: ...


class Clock(Protocol):
    def now_iso(self) -> str: ...
