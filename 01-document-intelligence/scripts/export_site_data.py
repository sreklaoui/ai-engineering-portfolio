"""Generate the page's data from evals/runs/: the run reports, a summary of the gold set and the gold set.

Usage (the page reads only meta.json and runs/; scripts/build_pages.sh drops gold_set.json):
    python scripts/export_site_data.py site/data
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from contract_extraction.domain.fields import FIELDS


def main(dest: Path) -> None:
    runs_dest = dest / "runs"
    if runs_dest.exists():
        shutil.rmtree(runs_dest)
    runs_dest.mkdir(parents=True)
    for path in (ROOT / "evals" / "runs").glob("*.json"):
        shutil.copy2(path, runs_dest / path.name)

    gold = json.loads((ROOT / "src/contract_extraction/resources/gold_set_v1.json").read_text())
    (dest / "gold_set.json").write_text(json.dumps(gold, ensure_ascii=False), encoding="utf-8")
    meta = {
        "version": gold["version"],
        "source": gold["source"],
        "selection": gold["selection"],
        "fields": [
            {
                "key": f.key,
                "label": f.label,
                "kind": f.kind,
                "definition": f.definition,
                "present_in": sum(1 for c in gold["contracts"] if c["gold"][f.key]),
            }
            for f in FIELDS
        ],
        "contracts": [
            {
                "id": c["id"],
                "title": c["title"],
                "chars": len(c["text"]),
                "fields_present": [k for k, v in c["gold"].items() if v],
            }
            for c in gold["contracts"]
        ],
    }
    (dest / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"exported {len(list(runs_dest.glob('*.json'))) - 1} runs and the gold set to {dest}")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
