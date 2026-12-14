"""Composition root: the only module that knows every concrete adapter.

Inbound adapters receive a ``Container`` and call use cases on it; they never construct an
adapter themselves. Configuration comes from an environment object, which is ``os.environ``
locally and the Worker's ``env`` binding on Cloudflare.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from .adapters.outbound.clock import SystemClock
from .adapters.outbound.gold_set_json import JsonGoldSetRepository
from .adapters.outbound.keyword_baseline import KeywordBaselineExtractor
from .adapters.outbound.openrouter_llm import OpenRouterExtractor
from .adapters.outbound.report_store import InMemoryReportStore, JsonFileReportStore
from .application.ports import Extractor, ReportStore
from .application.use_cases import (
    DescribeGoldSet,
    GetContract,
    LiveModeDisabled,
    RunEvaluation,
)

GOLD_SET_PATH = Path(__file__).parent / "resources" / "gold_set_v1.json"

# Open-weight gpt-oss first: the main model under test. The others stay for comparison.
DEFAULT_LIVE_MODELS = (
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "google/gemini-2.5-flash",
    "openai/gpt-4.1-mini",
    "anthropic/claude-haiku-4.5",
)
DEFAULT_ALLOWED_ORIGINS = (
    "https://sreklaoui.github.io",
    "https://rkhc.dev",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
)


def _env(env: Any, key: str, default: str | None = None) -> str | None:
    """Read a setting from a dict-like (os.environ) or attribute-style (Worker env) object."""
    if env is None:
        return default
    value = getattr(env, key, None)
    if value is None and isinstance(env, Mapping):
        value = env.get(key)
    return default if value in (None, "") else str(value)


@dataclass(frozen=True)
class Settings:
    openrouter_api_key: str | None
    live_access_code: str | None
    live_models: tuple[str, ...]
    max_live_contracts: int
    allowed_origins: tuple[str, ...]
    public_url: str | None

    @classmethod
    def from_env(cls, env: Any) -> Settings:
        models = _env(env, "LIVE_MODELS")
        origins = _env(env, "ALLOWED_ORIGINS")
        return cls(
            openrouter_api_key=_env(env, "OPENROUTER_API_KEY"),
            live_access_code=_env(env, "LIVE_ACCESS_CODE"),
            live_models=tuple(m.strip() for m in models.split(",")) if models else DEFAULT_LIVE_MODELS,
            max_live_contracts=int(_env(env, "MAX_LIVE_CONTRACTS", "3") or 3),
            allowed_origins=(
                tuple(o.strip() for o in origins.split(",")) if origins else DEFAULT_ALLOWED_ORIGINS
            ),
            public_url=_env(env, "PUBLIC_URL"),
        )

    @property
    def live(self) -> bool:
        # Fail closed: a key without an access code would let any visitor spend it.
        return bool(self.openrouter_api_key and self.live_access_code)


@lru_cache(maxsize=1)
def _gold_set() -> JsonGoldSetRepository:
    return JsonGoldSetRepository(json.loads(GOLD_SET_PATH.read_text(encoding="utf-8")))


class Container:
    def __init__(self, settings: Settings, reports: ReportStore | None = None) -> None:
        self.settings = settings
        gold = _gold_set()
        self.gold = gold
        self.run_evaluation = RunEvaluation(gold, reports or InMemoryReportStore(), SystemClock())
        self.describe_gold_set = DescribeGoldSet(gold)
        self.get_contract = GetContract(gold)

    def baseline(self) -> Extractor:
        return KeywordBaselineExtractor()

    def llm(self, model: str) -> Extractor:
        if not self.settings.openrouter_api_key:
            raise LiveModeDisabled("OPENROUTER_API_KEY is not set")
        return OpenRouterExtractor(
            api_key=self.settings.openrouter_api_key,
            model=model,
            referer=self.settings.public_url,
        )


def build_container(env: Any, results_dir: Path | None = None) -> Container:
    reports = JsonFileReportStore(results_dir) if results_dir else None
    return Container(Settings.from_env(env), reports)
