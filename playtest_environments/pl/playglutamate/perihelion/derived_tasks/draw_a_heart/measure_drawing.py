"""Measure a drawing without Docker: `uv run python <this file> <heart.json> [picture.png]`."""

from __future__ import annotations

import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent
ENVIRONMENT = TASK.parents[1] / "environment"
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(TASK / "task" / "workspace"), str(ENVIRONMENT), str(REPOSITORY)]

from measure import main  # noqa: E402

if __name__ == "__main__":
    main()
