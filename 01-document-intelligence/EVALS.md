# Evals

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

Correctness rule: see D-004 in `DECISIONS.md`.

## Gold set

`cuad-test-40-v1`: 40 contracts from the CUAD v1 test split, ≤ 80k characters, seed 7
(D-002). 400 (contract, field) pairs, 222 with a lawyer label. Known bias: no long contracts.

## Results

One row per run. Rows are never deleted. Full reports in `results/`.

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
