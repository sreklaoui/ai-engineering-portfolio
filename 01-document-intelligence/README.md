# 01 · Contract field extraction (CUAD)

Messy commercial contracts in, validated fields out, each one backed by a quote that is checked
against the text and scored against lawyer labels.

- **Demo:** https://sreklaoui.github.io/portfolio/document-intelligence/
- **Live API:** https://contracts.rkhc.dev/api/status (live only while a key is set)
- **Decisions:** [DECISIONS.md](DECISIONS.md) · **Evals:** [EVALS.md](EVALS.md)

## Architecture

```
                 inbound adapters                       outbound adapters
  CLI (__main__) ─┐                                  ┌─ KeywordBaselineExtractor
  FastAPI ────────┼─▶ application ──▶ ports ◀────────┼─ OpenRouterExtractor (httpx + Pydantic)
  CF Worker ──────┘   RunEvaluation    Extractor     ├─ JsonGoldSetRepository
                      DescribeGoldSet  GoldSet       ├─ JsonFile / InMemory ReportStore
                      GetContract      ReportStore   └─ SystemClock
                           │           Clock
                           ▼
                        domain: fields · grounding · scoring   (stdlib only)
```

`bootstrap.py` is the only module that knows the concrete adapters. The rules are checked by
`tests/test_architecture.py` and `lint-imports`.

## Run it

```bash
uv sync
uv run pytest                                     # 14 tests, incl. architecture
uv run python -m contract_extraction              # keyword baseline over the gold set
OPENROUTER_API_KEY=... uv run python -m contract_extraction --extractor llm --model google/gemini-2.5-flash
uv run uvicorn contract_extraction.asgi:app --port 8765   # local API
```

Rebuild the gold set from CUAD: download `data.zip` from
https://github.com/TheAtticusProject/cuad, unzip, then
`uv run python scripts/build_gold_set.py path/to/test.json`.

## Run the whole stack locally (Docker)

From the monorepo root, with the website repo checked out next to it:

```bash
cp .env.example .env        # put OPENROUTER_API_KEY in .env to enable live model runs
docker compose up --build
# http://localhost:8000/portfolio/document-intelligence/   (uses the API on :8765)
```

The CLI also reads `.env` from the monorepo root.

## Deploy (Cloudflare Python Worker)

```bash
uv tool install workers-py
pywrangler deploy                                  # serves contracts.rkhc.dev
npx wrangler secret put OPENROUTER_API_KEY         # live on, before a demo
npx wrangler secret delete OPENROUTER_API_KEY      # live off
```

## Data

CUAD v1, The Atticus Project, CC BY 4.0. The 40 contracts in
`src/contract_extraction/resources/gold_set_v1.json` are copied from it with their labels.
