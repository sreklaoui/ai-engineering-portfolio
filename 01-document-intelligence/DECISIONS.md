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
  seeded random sample of 40 (seed 7). `scripts/build_gold_set.py` rebuilds it exactly.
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
