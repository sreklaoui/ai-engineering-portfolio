# Decisions

One entry per decision, written when it was taken. Each says what was rejected and why.

## D-001 — Strict hexagonal architecture, enforced by tests

- **Date:** 2026-12-13
- **Context:** the same extraction and eval code has to run in three places: a CLI for batch
  evals, uvicorn locally, and a Cloudflare Python Worker (Pyodide) for live demos.
- **Options:** a plain script; a layered app with conventions; ports and adapters with the rules
  checked automatically.
- **Decision:** ports and adapters. `domain` is stdlib only; `application` sees only `domain`;
  inbound and outbound adapters never import each other; only the entry points
  (`__main__`, `asgi`, `worker_entry`) know `bootstrap`, the composition root.
- **Evidence:** `tests/test_architecture.py` plus four import-linter contracts in `pyproject.toml`.
  Swapping the regex baseline for an LLM, or a file report store for memory in the Worker,
  touched only `bootstrap.py`.
- **Cost:** more files than a 300-line script would need.
- **Revisit if:** never for this project; the point of it is the demo.

## D-002 — Gold set: 40 contracts from CUAD's test split, ≤ 80k characters

- **Date:** 2026-12-13
- **Context:** need a labelled set small enough to run on every change, cheap enough for
  several models, and with each contract fitting one model call.
- **Options:** the full 510 contracts; a random 40 of all; a random 40 of short contracts.
- **Decision:** test split only (102 contracts), drop the 17 over 80k chars (about 20k tokens),
  seeded random sample of 40 (seed 7). `evals/build_gold_set.py` rebuilds it exactly.
- **Evidence:** median CUAD contract is 33k chars but the longest is 338k; one call per contract
  keeps cost per run around cents and removes chunking as a confound in the first comparison.
- **Cost:** long contracts, where chunking and retrieval matter most, are not measured yet.
  That is the next experiment, not a hidden gap.
- **Revisit if:** the eval moves on to chunking strategies.

## D-003 — Ten fields, four entities and six clauses

- **Date:** 2026-12-13
- **Context:** CUAD has 41 categories; per-field numbers need enough positives to mean anything.
- **Decision:** Parties, Agreement/Effective/Expiration Date, Governing Law, Renewal Term,
  Anti-Assignment, Cap On Liability, Exclusivity, Termination For Convenience. Frequent fields
  (Parties ~100%) next to rarer ones (Renewal Term 9/40 here) so the report shows where
  extraction is easy and where it is not.
- **Cost:** rare but high-stakes categories (Uncapped Liability, Change of Control) are out.

## D-004 — What counts as correct: the quote must land on what the lawyers marked

- **Date:** 2026-12-13
- **Context:** CUAD labels are text spans, not normalised values, and the same field is phrased
  many ways. Exact string match would punish correct answers; a lenient LLM judge would hide
  wrong ones.
- **Options:** exact match; token overlap with the gold text; LLM-as-judge; char overlap with
  gold spans after locating the quote in the contract.
- **Decision:** unit is (contract, field). Correct when at least one quote, found in the
  contract, has ≥ 50% of its characters inside the gold spans. Present-in-both but pointing at
  the wrong place counts as one FP and one FN, because a reviewer would be sent to the wrong
  clause.
- **Evidence:** an oracle that quotes the gold span scores P = R = 1.0 (test), and quoting the
  whole contract to be safe scores as a miss (test).
- **Cost:** a correct answer quoting a different but equivalent clause than the one marked is
  scored wrong. Watch for it in the per-document view.

## D-005 — Every quote is checked against the text; ungrounded quotes are a health signal

- **Date:** 2026-12-13
- **Context:** a model can paraphrase a clause and present it as a quote. That is the failure
  that would make a legal team stop trusting the tool.
- **Decision:** normalise whitespace, quote styles, dashes and case, then require the quote to
  exist in the contract. The ungrounded-quote rate is reported for every run, separate from
  accuracy.
- **Found while building:** a short quote (a party name) appears many times and the lawyers
  marked only some occurrences. Matching only the first occurrence scored the oracle at
  P = 0.977. Fixed by checking every occurrence.

## D-006 — A keyword baseline before any model

- **Date:** 2026-12-13
- **Decision:** regex rules per field, quoting the value for entity fields and the sentence for
  clauses. It cannot hallucinate and costs nothing, so every LLM number has to beat
  micro F1 0.554 to justify its cost.
- **Found while building:** the first baseline quoted whole sentences for dates and parties and
  scored F1 0.000 on Agreement Date, because the gold spans for entities are just the value.
  The scoring rule from D-004 was right; the baseline was wrong.

## D-007 — Live runs on a Cloudflare Python Worker, switched by a secret

- **Date:** 2026-12-13
- **Context:** the website must work with no model access at all (studying the results), and
  run real extractions during an interview when I choose.
- **Decision:** the website ships precomputed reports. The Worker serves the gold set and, only
  when the `OPENROUTER_API_KEY` secret is set, runs up to 3 contracts with an allowlisted model.
  The page asks `GET /api/status` and shows Live or Offline.
- **Cost:** while live, anyone with the page can spend the key. Limited by a model allowlist,
  3 contracts per call, and a credit limit on the OpenRouter key itself.
- **Superseded in part by D-009:** model runs now also need an access code.

## D-008 — gpt-oss as the main model, routed only to providers that enforce the schema

- **Date:** 2026-12-14
- **Context:** the point of the project is reading a company's private documents. An open-weight
  model can be run on the company's own servers, so the contracts never leave it; a closed API
  model cannot.
- **Options:** a closed model behind an API (Gemini Flash, GPT-4.1 mini, Claude Haiku) as the main
  one; an open-weight model as the main one, closed ones only for comparison.
- **Decision:** `openai/gpt-oss-120b` is the default for `make eval-llm` and first in the live
  allowlist, with `gpt-oss-20b` next to it to measure what the smaller size costs in quality.
  Closed models stay in the allowlist as reference points. Every call sets
  `provider.require_parameters`, so OpenRouter only routes to hosts that honour
  `response_format`.
- **Cost:** OpenRouter still serves gpt-oss from third-party hosts, so this measures the model, not
  a self-hosted deployment; latency and cost will differ on own hardware.
- **Revisit if:** gpt-oss can't beat the baseline's F1 0.554, or self-hosting becomes the next
  experiment.

## D-009 — Model runs on the public page need an access code

- **Date:** 2026-12-14
- **Context:** D-007 made the switch the key itself: while it was set, anyone with the page could
  spend it. I want to run models myself in a demo without opening the key to every visitor, and
  without remembering to delete the secret afterwards.
- **Options:** keep switching the secret on and off; an admin page with a login and a stored
  on/off flag (needs KV and auth); a code in the URL (leaks through history, logs and shared
  screens); a code the page asks for and the server checks.
- **Decision:** a `LIVE_ACCESS_CODE` secret. Model runs need the key *and* the code, and the
  request must carry it in `X-Access-Code` (compared in constant time). Without a code configured
  the API reports live off, so a key alone never opens it. The baseline stays open: it costs
  nothing. The page shows “Have a code?”, and remembers a code that worked in `localStorage`.
- **Cost:** no rate limiting (the Worker is stateless), so the code must be long and random; the
  credit limit on the key bounds the damage if it leaks.
- **Revisit if:** more than one person needs access, or runs need to be logged per person.

## D-010 — The page tells the story; no live runs on it

- **Date:** 2026-12-14
- **Context:** the page had a “Try it now” box per solution and a per-contract explorer. Neither
  helped someone studying the project or following a demo: the progress across versions does.
- **Decision:** the page shows only precomputed runs: the problem, how it is graded, the baseline
  and the model against it. It no longer calls the API and no longer loads the gold set.
- **Cost:** no live demo from the page. The API, its live mode and the access code (D-007, D-009)
  stay for local use and the CLI.
- **Revisit if:** the Worker stays unused for the next projects; then remove it.

## D-011 — The page is published from this repo, not copied into the website

- **Date:** 2026-12-14
- **Context:** the page lived here and was copied into the website repo to publish it. Two copies
  of the same HTML and data, kept in step by hand, drift; and this repo is public while the website
  repo is not the place for project code.
- **Options:** copy into the website repo; have the website fetch the page or data at runtime;
  publish from this repo with GitHub Pages, which serves a user's project repos under the same
  domain as their site.
- **Decision:** GitHub Pages from this repo, built by `.github/workflows/pages.yml`, at
  `sreklaoui.github.io/ai-engineering-portfolio/01-document-intelligence/`. The data is generated
  from `results/` at publish time, so a new run is published by committing its report. The page
  links the website's stylesheet and nav by absolute path, which works because it is the same
  domain. The website keeps only the portfolio index, one card per project.
- **Cost:** the page depends on the website's `/blog/blog.css`; a change there restyles it.

## D-012 — The eval gets its own folder

- **Date:** 2026-12-14
- **Context:** the eval was spread over `EVALS.md`, `results/` and `scripts/build_gold_set.py`, with
  the grader in `domain/`. All of it worked, but someone opening the repo couldn't see at a glance
  that the project is built around an eval.
- **Decision:** `evals/` holds what a reader looks for: `README.md` (what is measured and why, the
  grader and the tests that pin it, every result, known limits), `runs/` (one report per run) and
  `build_gold_set.py`. The grader stays in `domain/`, where the hexagon puts business rules, and
  the gold set stays inside the package because the Worker reads it from there; the README links
  both.
- **Revisit when:** project 02 starts. Scoring and reporting will repeat across projects, and a
  shared eval package at the repo root may then be worth it.
