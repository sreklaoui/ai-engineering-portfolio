"""``python -m contract_extraction``: batch evals from the command line."""

import os
import sys
from pathlib import Path

from .adapters.inbound.cli import run
from .bootstrap import build_container

PROJECT_DIR = Path(__file__).resolve().parents[2]
RESULTS_DIR = PROJECT_DIR / "evals" / "runs"


def _load_dotenv(*paths: Path) -> None:
    """Minimal .env reader: KEY=VALUE lines; real environment variables win."""
    for path in paths:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip().strip('"').strip("'")
            if value:
                os.environ.setdefault(key.strip(), value)


if __name__ == "__main__":
    _load_dotenv(PROJECT_DIR / ".env", PROJECT_DIR.parent / ".env")
    sys.exit(run(sys.argv[1:], lambda: build_container(os.environ, results_dir=RESULTS_DIR)))
