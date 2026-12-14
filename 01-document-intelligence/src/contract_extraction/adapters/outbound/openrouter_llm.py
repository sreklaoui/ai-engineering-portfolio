"""LLM extractor behind OpenRouter, one call per contract.

This adapter is the anti-corruption layer for model output: the raw JSON is validated with
Pydantic here and mapped into domain objects, so nothing malformed reaches the application.
If the first answer fails validation, the model gets one retry with the validation error;
``schema_valid_first_try`` records whether that was needed.
"""

from __future__ import annotations

import json
import time

import httpx
from pydantic import BaseModel, Field, ValidationError

from ...domain.model import Contract, ExtractedField, Extraction, ExtractionUsage, FieldSpec

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MAX_QUOTE_CHARS = 600

SYSTEM_PROMPT = """You review commercial contracts for a legal team.

For each requested field, decide whether the contract contains it. If it does:
- copy 1 to 3 quotes from the contract that a lawyer would highlight for this field; for
  entity fields (parties, dates) quote only the name or the date as written, not the sentence;
- each quote must be copied character for character from the contract: no paraphrasing, no
  ellipses, no added words, at most {max_quote} characters; prefer the shortest passage that
  fully supports the answer;
- give a short normalised value (e.g. a date as YYYY-MM-DD, a jurisdiction, party names
  separated by "; ", or a one-line summary of the clause).
If the field is not in the contract, set present to false and leave quotes empty.
Answer only with JSON matching the schema."""


class _FieldOut(BaseModel):
    field: str
    present: bool
    quotes: list[str] = Field(default_factory=list)
    value: str | None = None


class _ExtractionOut(BaseModel):
    fields: list[_FieldOut]


def _json_schema(keys: list[str]) -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["fields"],
        "properties": {
            "fields": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["field", "present", "quotes", "value"],
                    "properties": {
                        "field": {"type": "string", "enum": keys},
                        "present": {"type": "boolean"},
                        "quotes": {"type": "array", "items": {"type": "string"}},
                        "value": {"type": ["string", "null"]},
                    },
                },
            }
        },
    }


def _user_prompt(contract: Contract, fields: tuple[FieldSpec, ...]) -> str:
    catalogue = "\n".join(f"- {f.key} ({f.label}, {f.kind}): {f.definition}" for f in fields)
    return f"Fields:\n{catalogue}\n\nContract \"{contract.title}\":\n<contract>\n{contract.text}\n</contract>"


def _parse(content: str, wanted: tuple[FieldSpec, ...]) -> dict[str, ExtractedField]:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    parsed = _ExtractionOut.model_validate(json.loads(text))
    allowed = {f.key for f in wanted}
    out: dict[str, ExtractedField] = {}
    for f in parsed.fields:
        if f.field not in allowed:
            continue
        quotes = tuple(q.strip() for q in f.quotes if q.strip())[:3]
        out[f.field] = ExtractedField(
            field=f.field,
            present=f.present and bool(quotes),
            quotes=quotes,
            value=f.value,
        )
    missing = allowed - out.keys()
    if missing:
        raise ValueError(f"missing fields in answer: {sorted(missing)}")
    return out


class OpenRouterExtractor:
    name = "llm"

    def __init__(
        self,
        api_key: str,
        model: str,
        client: httpx.AsyncClient | None = None,
        timeout_s: float = 120.0,
        referer: str | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._client = client
        self._timeout = timeout_s
        self._referer = referer

    @property
    def model(self) -> str:
        return self._model

    async def _call(self, client: httpx.AsyncClient, messages: list[dict], schema: dict) -> dict:
        headers = {"Authorization": f"Bearer {self._api_key}", "X-Title": "contract-extraction-cuad"}
        if self._referer:
            headers["HTTP-Referer"] = self._referer
        body = {
            "model": self._model,
            "messages": messages,
            "temperature": 0,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "extraction", "strict": True, "schema": schema},
            },
            "usage": {"include": True},
            # Only route to providers that honour response_format. Open-weight models such as
            # gpt-oss are served by many providers and not all of them enforce the schema; a
            # silent fallback would show up as schema failures that are the host's, not the model's.
            "provider": {"require_parameters": True},
        }
        resp = await client.post(OPENROUTER_URL, headers=headers, json=body, timeout=self._timeout)
        resp.raise_for_status()
        return resp.json()

    async def extract(self, contract: Contract, fields: tuple[FieldSpec, ...]) -> Extraction:
        schema = _json_schema([f.key for f in fields])
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT.format(max_quote=MAX_QUOTE_CHARS)},
            {"role": "user", "content": _user_prompt(contract, fields)},
        ]
        started = time.perf_counter()
        cost = 0.0
        tokens_in = tokens_out = 0
        first_try = True

        client = self._client or httpx.AsyncClient()
        try:
            for attempt in range(2):
                data = await self._call(client, messages, schema)
                usage = data.get("usage") or {}
                cost += float(usage.get("cost") or 0.0)
                tokens_in += int(usage.get("prompt_tokens") or 0)
                tokens_out += int(usage.get("completion_tokens") or 0)
                content = data["choices"][0]["message"].get("content") or ""
                try:
                    parsed = _parse(content, fields)
                    break
                except (ValueError, ValidationError) as exc:
                    first_try = False
                    if attempt == 1:
                        raise
                    messages += [
                        {"role": "assistant", "content": content},
                        {
                            "role": "user",
                            "content": f"That answer is invalid: {exc}. Reply again with JSON only.",
                        },
                    ]
        finally:
            if self._client is None:
                await client.aclose()

        return Extraction(
            contract_id=contract.id,
            fields=parsed,
            usage=ExtractionUsage(
                latency_s=time.perf_counter() - started,
                cost_usd=cost,
                input_tokens=tokens_in,
                output_tokens=tokens_out,
            ),
            schema_valid_first_try=first_try,
        )
