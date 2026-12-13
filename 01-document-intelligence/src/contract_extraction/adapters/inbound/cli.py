"""Command-line inbound adapter: runs the batch evals whose reports the website publishes."""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Callable

from ...application.use_cases import RunEvaluationCommand
from .services import Services


def _fmt(x: float | None) -> str:
    return "  -  " if x is None else f"{x:.3f}"


def run(argv: list[str] | None, services: Callable[[], Services]) -> int:
    parser = argparse.ArgumentParser(prog="contract-eval")
    parser.add_argument("--extractor", choices=["keyword-baseline", "llm"], default="keyword-baseline")
    parser.add_argument("--model", help="OpenRouter model id, required for --extractor llm")
    parser.add_argument("--contracts", nargs="*", help="contract ids (default: whole gold set)")
    parser.add_argument("--limit", type=int, help="only the first N contracts of the gold set")
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args(argv)

    s = services()
    if args.extractor == "llm":
        if not args.model:
            parser.error("--model is required with --extractor llm")
        extractor = s.llm(args.model)
    else:
        extractor = s.baseline()

    ids = tuple(args.contracts) if args.contracts else None
    if ids is None and args.limit:
        ids = tuple(i.contract.id for i in s.gold.list()[: args.limit])

    report = asyncio.run(
        s.run_evaluation(
            RunEvaluationCommand(extractor=extractor, contract_ids=ids, concurrency=args.concurrency)
        )
    )

    print(f"run {report.run_id}  ({report.health.documents} contracts)")
    print(f"{'field':32} {'P':>6} {'R':>6} {'F1':>6}   tp  fp  fn  tn")
    for key, c in report.per_field.items():
        print(f"{key:32} {_fmt(c.precision):>6} {_fmt(c.recall):>6} {_fmt(c.f1):>6}  "
              f"{c.tp:3} {c.fp:3} {c.fn:3} {c.tn:3}")
    o = report.overall
    print(f"{'OVERALL (micro)':32} {_fmt(o.precision):>6} {_fmt(o.recall):>6} {_fmt(o.f1):>6}")
    h = report.health
    print(f"ungrounded quotes {_fmt(h.ungrounded_quote_rate)}  schema ok 1st try "
          f"{_fmt(h.schema_valid_first_try_rate)}  errors {h.errors}  "
          f"p50 {_fmt(h.latency_p50_s)}s p95 {_fmt(h.latency_p95_s)}s  "
          f"$/doc {_fmt(h.cost_per_document_usd)}")
    return 0
