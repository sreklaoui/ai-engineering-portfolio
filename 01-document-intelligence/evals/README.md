# Evals

The eval was built before any model was called: an answer key, a grader that is itself tested,
and a dumb baseline to beat. Every model is then run against the same 400 questions, and every
run is kept. The page shows the results:
https://sreklaoui.github.io/ai-engineering-portfolio/01-document-intelligence/#evals

| What | Where |
|------|-------|
| This page: what is measured, why, every result and what it taught | `evals/README.md` |
| One JSON report per run, never deleted | [`runs/`](runs/) |
| How the answer key was built from CUAD | [`build_gold_set.py`](build_gold_set.py) |
| The answer key itself (shipped inside the package, the live API reads it) | [`gold_set_v1.json`](../src/contract_extraction/resources/gold_set_v1.json) |
| The grader | [`domain/grounding.py`, `domain/scoring.py`](../src/contract_extraction/domain/) |
| Tests that pin the grader | [`tests/test_domain.py`](../tests/test_domain.py), [`tests/test_application_and_adapters.py`](../tests/test_application_and_adapters.py) |

## Run one

```bash
make eval                                   # keyword baseline over the 40 contracts
make eval-llm                               # gpt-oss-120b (MODEL=... for another)
git add evals/runs && git commit && git push   # published on the page by CI
```

## The answer key

`cuad-test-40-v1`: 40 contracts from the CUAD v1 test split, ≤ 80k characters, seed 7
(D-002). 10 fields (D-003), so 400 (contract, field) questions, 222 with a lawyer label and 178
where the right answer is “not there”. Known bias: no long contracts.

## The grader

- **A question is right only if the quote lands on what the lawyers marked:** at least one quote,
  found in the contract, with ≥ 50% of its characters inside the marked span. Pointing at the wrong
  clause counts as a false alarm *and* a miss (D-004). No LLM-as-judge: the check is exact.
- **Every quote is looked up in the contract** after normalising whitespace, quote marks, dashes and
  case. A quote that isn't there is counted as ungrounded, separately from accuracy (D-005).

The grader is tested like any other code, because a wrong ruler makes every number wrong:

- an oracle that quotes the gold spans scores P = R = 1.0 (`test_oracle_scores_perfectly`);
- a quote mostly outside the marked span is a miss, so quoting the whole contract can't game it
  (`test_quote_must_be_mostly_inside_gold`);
- paraphrases are rejected, cosmetic differences are not
  (`test_grounder_rejects_paraphrase`, `test_grounder_tolerates_whitespace_case_and_curly_quotes`);
- every one of the five outcomes is pinned (`test_outcomes`).

Building it caught its own bug: matching only the first occurrence of a short quote scored the
oracle at 0.977, because lawyers mark only some occurrences of a party name. Fixed by checking
every occurrence (D-005).

## What is measured and why

| Metric | Question it answers | How |
|--------|--------------------|-----|
| Precision per field | When it says a field is there, is it pointing at the right clause? | TP / (TP + FP) over (contract, field) pairs |
| Recall per field | Of the clauses lawyers marked, how many did it find? | TP / (TP + FN) |
| Micro F1 | One number to compare runs | over all 400 pairs |
| Ungrounded quote rate | Is it inventing citations? | quotes not found in the contract / all quotes |
| Schema valid first try | Is the output contract stable? | share of documents parsed without a retry |
| Error rate | Does the pipeline fall over? | documents with a provider or parsing error |
| $/document, p50/p95 latency | Can this run in production? | from OpenRouter usage and wall clock |

F1 and not plain accuracy: 178 of the 400 answers are “not there”, so a program that never finds
anything scores 45% accuracy (75% on Exclusivity) and 0 F1. F1 counts a miss and a false alarm as
equally bad; for a legal reviewer a miss is probably worse, which is why precision and recall are
always reported next to it.

## Results

One row per run, never deleted. Full reports in [`runs/`](runs/).

| Date | Run | P | R | F1 | Ungrounded | $/doc | p95 | Notes |
|------|-----|---|---|----|-----------|-------|-----|-------|
| 2026-12-13 | keyword-baseline | 0.615 | 0.505 | 0.554 | 0.000 | 0 | 0.01 s | regex rules; quotes value for entities |
| 2026-12-14 | gpt-oss-120b | 0.748 | 0.694 | 0.720 | 0.046 | 0.0009 | 26.2 s | 12 quotes not in the text: the model tidied dirty text |

## Findings

- Baseline is strong where wording is formulaic (Anti-Assignment 0.78, Renewal Term 0.71,
  Governing Law 0.70) and weak where the concept is spread or phrased many ways (Exclusivity 0.19,
  Cap On Liability 0.24, Effective Date 0.30).
- Exclusivity false positives come from "exclusive" used in other senses: exclusive remedy,
  courts having exclusive jurisdiction, "sole and exclusive property", prices "exclusive of"
  taxes. Telling these apart needs the meaning of the clause, which is the first thing an LLM
  should fix.
- gpt-oss-120b beats the baseline by 17 points, most on the clauses that need meaning:
  Exclusivity 0.19 → 0.67, Termination for Convenience 0.33 → 0.78, Renewal Term 0.71 → 1.00.
  It barely moves Cap On Liability (0.24 → 0.25) and slips on Agreement Date (0.72 → 0.70).
- Its 12 ungrounded quotes are corrections of the contract's own noise, not inventions:
  “as as of this 1s t day” quoted as “as of this 1st day”, hyphens swapped for non-breaking ones.
  A prompt asking it to copy mistakes as they are was tried: ungrounded quotes fell 12 → 3, but F1
  moved ~1 point in a single run, within run-to-run noise. Not kept: it didn't change the story.

## Known limits

- **One run per configuration.** Models are not fully deterministic even at temperature 0, and
  per-field numbers rest on 9 to 40 positives, so differences of a few points are noise until runs
  are repeated.
- **No long contracts** (D-002): nothing here says how chunking or retrieval would do.
- **The answer key marks some spans and not equivalent ones elsewhere:** a correct quote of a
  different but equivalent clause is scored wrong (D-004).
