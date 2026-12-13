"""Gold set stored as one JSON file built from CUAD by ``scripts/build_gold_set.py``."""

from __future__ import annotations

import json
from pathlib import Path

from ...domain.fields import FIELD_KEYS
from ...domain.model import Contract, GoldField, LabelledContract, Span


class JsonGoldSetRepository:
    def __init__(self, document: dict) -> None:
        self._version: str = document["version"]
        self._items: dict[str, LabelledContract] = {}
        for raw in document["contracts"]:
            contract = Contract(id=raw["id"], title=raw["title"], text=raw["text"])
            gold = {
                key: GoldField(
                    field=key,
                    spans=tuple(Span(s, e) for s, e in raw["gold"].get(key, [])),
                )
                for key in FIELD_KEYS
            }
            self._items[contract.id] = LabelledContract(contract=contract, gold=gold)

    @classmethod
    def from_path(cls, path: Path) -> JsonGoldSetRepository:
        return cls(json.loads(path.read_text(encoding="utf-8")))

    @property
    def version(self) -> str:
        return self._version

    def list(self) -> list[LabelledContract]:
        return list(self._items.values())

    def get(self, contract_id: str) -> LabelledContract | None:
        return self._items.get(contract_id)
