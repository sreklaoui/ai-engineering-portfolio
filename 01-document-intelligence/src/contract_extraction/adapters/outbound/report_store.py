"""Report stores: JSON files on disk for batch runs, memory for the stateless Worker."""

from __future__ import annotations

import json
from pathlib import Path

from ...application.report import EvalReport


class JsonFileReportStore:
    """Writes ``<run_id>.json`` plus an ``index.json`` the website reads."""

    def __init__(self, directory: Path) -> None:
        self._dir = directory

    def save(self, report: EvalReport) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        (self._dir / f"{report.run_id}.json").write_text(
            json.dumps(report.to_dict(), indent=1, ensure_ascii=False), encoding="utf-8"
        )
        summaries = [s for s in self.list() if s["run_id"] != report.run_id]
        summaries.append(report.summary())
        summaries.sort(key=lambda s: s["created_at"])
        (self._dir / "index.json").write_text(json.dumps(summaries, indent=1), encoding="utf-8")

    def list(self) -> list[dict]:
        index = self._dir / "index.json"
        return json.loads(index.read_text(encoding="utf-8")) if index.exists() else []

    def get(self, run_id: str) -> dict | None:
        path = self._dir / f"{run_id}.json"
        if path.parent != self._dir or not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))


class InMemoryReportStore:
    def __init__(self) -> None:
        self._reports: dict[str, dict] = {}

    def save(self, report: EvalReport) -> None:
        self._reports[report.run_id] = report.to_dict()

    def list(self) -> list[dict]:
        return [
            {k: v for k, v in r.items() if k not in ("documents", "fields", "health")}
            for r in self._reports.values()
        ]

    def get(self, run_id: str) -> dict | None:
        return self._reports.get(run_id)
