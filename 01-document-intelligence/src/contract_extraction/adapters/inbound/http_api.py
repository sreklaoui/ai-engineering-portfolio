"""HTTP inbound adapter (FastAPI). Runs under uvicorn locally and inside a Cloudflare Python Worker.

Offline vs live: the website always shows the precomputed reports it ships with. This API adds
the live part, and only when the server holds an OpenRouter key. ``GET /api/status`` is how the
page finds out which mode it is in.
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ...application.use_cases import LiveModeDisabled, RunEvaluationCommand, UnknownContract
from ...domain.fields import FIELD_KEYS
from .services import Services


class LiveRunRequest(BaseModel):
    extractor: str = Field("llm", pattern="^(llm|keyword-baseline)$")
    model: str | None = None
    contract_ids: list[str] = Field(..., min_length=1)
    fields: list[str] | None = None


def create_app(services_for: Callable[[Request], Services], allowed_origins: list[str]) -> FastAPI:
    app = FastAPI(title="Contract extraction (CUAD)", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["content-type"],
    )

    @app.get("/api/status")
    def status(request: Request) -> dict:
        s = services_for(request)
        return {
            "live": s.settings.live,
            "models": list(s.settings.live_models) if s.settings.live else [],
            "max_contracts": s.settings.max_live_contracts,
            "gold_set_version": s.gold.version,
        }

    @app.get("/api/gold-set")
    def gold_set(request: Request) -> dict:
        return services_for(request).describe_gold_set()

    @app.get("/api/contracts/{contract_id}")
    def contract(contract_id: str, request: Request) -> dict:
        try:
            return services_for(request).get_contract(contract_id)
        except UnknownContract:
            raise HTTPException(404, "unknown contract") from None

    @app.post("/api/evaluations")
    async def run_live(body: LiveRunRequest, request: Request) -> dict:
        s = services_for(request)
        if len(body.contract_ids) > s.settings.max_live_contracts:
            raise HTTPException(400, f"at most {s.settings.max_live_contracts} contracts per live run")
        if body.fields and not set(body.fields) <= set(FIELD_KEYS):
            raise HTTPException(400, "unknown field")
        if body.extractor == "keyword-baseline":
            extractor = s.baseline()
        else:
            if body.model not in s.settings.live_models:
                raise HTTPException(400, "model not allowed")
            try:
                extractor = s.llm(body.model)
            except LiveModeDisabled:
                raise HTTPException(503, "live mode is off") from None
        try:
            report = await s.run_evaluation(
                RunEvaluationCommand(
                    extractor=extractor,
                    contract_ids=tuple(body.contract_ids),
                    field_keys=tuple(body.fields) if body.fields else None,
                    mode="live",
                    concurrency=3,
                    persist=False,
                )
            )
        except UnknownContract as exc:
            raise HTTPException(404, f"unknown contract {exc}") from None
        return report.to_dict()

    return app
