"""What inbound adapters need from the composition root, stated as a Protocol.

Inbound adapters depend on this shape, never on ``bootstrap`` or on outbound adapters.
"""

from __future__ import annotations

from typing import Any, Protocol

from ...application.ports import Extractor
from ...application.use_cases import DescribeGoldSet, GetContract, RunEvaluation


class Services(Protocol):
    settings: Any
    gold: Any
    run_evaluation: RunEvaluation
    describe_gold_set: DescribeGoldSet
    get_contract: GetContract

    def baseline(self) -> Extractor: ...

    def llm(self, model: str) -> Extractor: ...
