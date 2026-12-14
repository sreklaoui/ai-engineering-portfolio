import json

import httpx
import pytest
from fastapi.testclient import TestClient

from contract_extraction.adapters.inbound.http_api import create_app
from contract_extraction.adapters.outbound.openrouter_llm import OpenRouterExtractor
from contract_extraction.application.use_cases import RunEvaluationCommand
from contract_extraction.bootstrap import build_container
from contract_extraction.domain.fields import FIELDS
from contract_extraction.domain.model import ExtractedField, Extraction, ExtractionUsage


class PerfectExtractor:
    """Test double: quotes the first gold span of every present field."""

    name = "oracle"
    model = None

    def __init__(self, gold):
        self._gold = gold

    async def extract(self, contract, fields):
        item = self._gold.get(contract.id)
        out = {}
        for f in fields:
            spans = item.gold[f.key].spans
            quote = contract.text[spans[0].start : spans[0].end] if spans else None
            out[f.key] = ExtractedField(f.key, bool(spans), (quote,) if quote else ())
        return Extraction(contract.id, out, ExtractionUsage(latency_s=0.1, cost_usd=0.0))


class BrokenExtractor:
    name = "broken"
    model = None

    async def extract(self, contract, fields):
        raise RuntimeError("provider down")


@pytest.fixture
def container():
    return build_container({})


async def test_oracle_scores_perfectly(container):
    report = await container.run_evaluation(
        RunEvaluationCommand(extractor=PerfectExtractor(container.gold), persist=False)
    )
    assert report.overall.precision == 1.0 and report.overall.recall == 1.0
    assert report.health.ungrounded_quote_rate == 0.0
    assert len(report.to_dict()["documents"]) == 40


async def test_one_failing_document_does_not_sink_the_run(container):
    ids = tuple(i.contract.id for i in container.gold.list()[:2])
    report = await container.run_evaluation(
        RunEvaluationCommand(extractor=BrokenExtractor(), contract_ids=ids, persist=False)
    )
    assert report.health.errors == 2 and report.health.error_rate == 1.0
    assert report.overall.tp == 0


async def test_baseline_runs_and_never_hallucinates(container):
    report = await container.run_evaluation(
        RunEvaluationCommand(extractor=container.baseline(), persist=False)
    )
    assert report.health.quotes_ungrounded == 0
    assert 0 < report.overall.recall < 1


def _openrouter_reply(fields_payload, cost=0.002):
    return {
        "choices": [{"message": {"content": json.dumps({"fields": fields_payload})}}],
        "usage": {"cost": cost, "prompt_tokens": 1000, "completion_tokens": 100},
    }


async def test_openrouter_adapter_retries_once_on_invalid_json(container):
    item = container.gold.list()[0]
    good = [{"field": f.key, "present": False, "quotes": [], "value": None} for f in FIELDS]
    replies = iter([{"choices": [{"message": {"content": "not json"}}], "usage": {"cost": 0.001}},
                    _openrouter_reply(good)])
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=next(replies))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        ex = OpenRouterExtractor("k", "some/model", client=client)
        result = await ex.extract(item.contract, FIELDS)

    assert result.schema_valid_first_try is False
    assert result.usage.cost_usd == pytest.approx(0.003)
    assert len(seen) == 2 and seen[1]["messages"][-1]["role"] == "user"
    assert all(not f.present for f in result.fields.values())


def _client(env):
    return TestClient(create_app(lambda _req: build_container(env), ["https://example.test"]))


def test_api_is_offline_without_key():
    client = _client({})
    assert client.get("/api/status").json()["live"] is False
    cid = client.get("/api/gold-set").json()["contracts"][0]["id"]
    r = client.post("/api/evaluations", json={"model": "google/gemini-2.5-flash", "contract_ids": [cid]})
    assert r.status_code == 503


def test_api_stays_offline_with_a_key_but_no_access_code():
    """Fail closed: the page is public, so a key alone would let any visitor spend it."""
    client = _client({"OPENROUTER_API_KEY": "k", "LIVE_MODELS": "a/b"})
    assert client.get("/api/status").json()["live"] is False
    cid = client.get("/api/gold-set").json()["contracts"][0]["id"]
    r = client.post("/api/evaluations", json={"model": "a/b", "contract_ids": [cid]},
                    headers={"X-Access-Code": ""})
    assert r.status_code == 503


def test_api_guards_live_runs():
    """Model runs spend the key, so they need the access code; the baseline is free and stays open."""
    code = {"X-Access-Code": "s3cret"}
    client = _client({"OPENROUTER_API_KEY": "k", "LIVE_ACCESS_CODE": "s3cret", "LIVE_MODELS": "a/b"})
    assert client.get("/api/status").json() == {
        "live": True, "models": ["a/b"], "max_contracts": 3, "gold_set_version": "cuad-test-40-v1"
    }
    ids = [c["id"] for c in client.get("/api/gold-set").json()["contracts"][:4]]
    assert client.post("/api/evaluations", json={"model": "a/b", "contract_ids": ids[:1]}).status_code == 401
    assert client.post("/api/evaluations", json={"model": "a/b", "contract_ids": ids[:1]},
                       headers={"X-Access-Code": "guess"}).status_code == 401
    assert client.post("/api/evaluations", json={"model": "x/y", "contract_ids": ids[:1]},
                       headers=code).status_code == 400
    assert client.post("/api/evaluations", json={"model": "a/b", "contract_ids": ids},
                       headers=code).status_code == 400
    r = client.post("/api/evaluations", json={"extractor": "keyword-baseline", "contract_ids": ids[:2]})
    assert r.status_code == 200 and r.json()["mode"] == "live" and len(r.json()["documents"]) == 2
