# 01 · Contract field extraction (CUAD)

Messy commercial contracts in, validated fields out, each one backed by a quote that is checked
against the text and scored against lawyer labels.

- **Page:** https://sreklaoui.github.io/ai-engineering-portfolio/01-document-intelligence/
- **Live API:** https://contracts.rkhc.dev/api/status (live only while a key is set)
- **Evals:** [evals/](evals/) · **Decisions:** [DECISIONS.md](DECISIONS.md)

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

From the monorepo root, with only Docker installed:

```bash
make eval                                         # keyword baseline over the 40 contracts
make eval-llm                                     # gpt-oss-120b over the 40 (MODEL=... for another)
```

Each run writes a report to `evals/runs/` and refreshes the page's data, where the AI tab compares
it with the baseline. With uv installed, the same from this folder:

```bash
uv sync
uv run pytest                                     # 14 tests, incl. architecture
uv run python -m contract_extraction              # keyword baseline over the gold set
OPENROUTER_API_KEY=... uv run python -m contract_extraction --extractor llm --model openai/gpt-oss-120b
uv run uvicorn contract_extraction.asgi:app --port 8765   # local API
```

Rebuild the gold set from CUAD: download `data.zip` from
https://github.com/TheAtticusProject/cuad, unzip, then
`uv run python evals/build_gold_set.py path/to/test.json`.

## Run the whole stack locally (Docker)

From the monorepo root, with the website repo checked out next to it:

```bash
cp .env.example .env        # put OPENROUTER_API_KEY in .env to enable live model runs
docker compose up --build
# http://localhost:8000/ai-engineering-portfolio/01-document-intelligence/
```

The CLI also reads `.env` from the monorepo root.

## The page

`site/index.html` is the project's page. Locally it is served from the working copy, so an edit
shows on reload. On every push to `main` that touches the page or `evals/runs/`,
`.github/workflows/pages.yml` regenerates its data from `evals/runs/` and publishes it to GitHub
Pages. To publish a new eval run, commit its report in `evals/runs/` and push.

## Deploy (Cloudflare Python Worker)

```bash
uv tool install workers-py
pywrangler deploy                                  # serves contracts.rkhc.dev
npx wrangler secret put OPENROUTER_API_KEY         # the key model runs spend
npx wrangler secret put LIVE_ACCESS_CODE           # the code you type on the page to run a model
npx wrangler secret delete OPENROUTER_API_KEY      # AI fully off
```

The keyword baseline runs live for anyone. Model runs need both secrets, and the caller must send
the code (the page asks for it once and remembers it). Set a credit limit on the OpenRouter key
as the last line of defence.

```bash
```

## Data

CUAD v1, The Atticus Project, CC BY 4.0. The 40 contracts in
`src/contract_extraction/resources/gold_set_v1.json` are copied from it with their labels.
