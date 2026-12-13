"""Build the gold set from CUAD's official test split.

Usage:
    python scripts/build_gold_set.py path/to/CUAD/test.json

Selection (recorded in DECISIONS.md, D-002): contracts of at most MAX_CHARS characters, so one
contract fits in one model call with room to spare, then a seeded random sample of SAMPLE_SIZE.
Only the test split is used, so nothing here was seen by models fine-tuned on CUAD's train split.
"""

from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from contract_extraction.domain.fields import FIELDS_BY_CUAD_LABEL

MAX_CHARS = 80_000
SAMPLE_SIZE = 40
SEED = 7
VERSION = "cuad-test-40-v1"
OUT = Path(__file__).resolve().parents[1] / "src" / "contract_extraction" / "resources" / "gold_set_v1.json"


def main(test_json: Path) -> None:
    data = json.loads(test_json.read_text(encoding="utf-8"))["data"]
    eligible = [d for d in data if len(d["paragraphs"][0]["context"]) <= MAX_CHARS]
    eligible.sort(key=lambda d: d["title"])
    sample = random.Random(SEED).sample(eligible, SAMPLE_SIZE)
    sample.sort(key=lambda d: d["title"])

    contracts = []
    for doc in sample:
        para = doc["paragraphs"][0]
        text = para["context"]
        gold: dict[str, list[list[int]]] = {spec.key: [] for spec in FIELDS_BY_CUAD_LABEL.values()}
        for qa in para["qas"]:
            label = re.search(r'"(.+?)"', qa["question"]).group(1)
            spec = FIELDS_BY_CUAD_LABEL.get(label)
            if spec is None:
                continue
            spans = set()
            for ans in qa["answers"]:
                start, end = ans["answer_start"], ans["answer_start"] + len(ans["text"])
                assert text[start:end] == ans["text"], (doc["title"], label)
                spans.add((start, end))
            gold[spec.key] = [list(s) for s in sorted(spans)]
        contracts.append(
            {
                "id": re.sub(r"[^a-z0-9]+", "-", doc["title"].lower()).strip("-")[:80],
                "title": doc["title"],
                "text": text,
                "gold": gold,
            }
        )

    OUT.write_text(
        json.dumps(
            {
                "version": VERSION,
                "source": "CUAD v1 test split (The Atticus Project), CC BY 4.0",
                "selection": {"max_chars": MAX_CHARS, "sample_size": SAMPLE_SIZE, "seed": SEED,
                              "eligible": len(eligible), "split_size": len(data)},
                "contracts": contracts,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"wrote {len(contracts)} contracts ({len(eligible)} eligible of {len(data)}) to {OUT}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
