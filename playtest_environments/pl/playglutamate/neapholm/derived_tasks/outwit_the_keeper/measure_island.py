"""Measure an island as the board does, without Docker: `uv run python <this file> <island.json>`."""

from __future__ import annotations

import json
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent
ENVIRONMENT = TASK.parents[1] / "environment"
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
PLACES = (TASK / "task" / "workspace", TASK / "task" / "verifier", ENVIRONMENT, REPOSITORY)
sys.path[:0] = [str(place) for place in PLACES]

from grade import LUCK  # noqa: E402
from islands import BadDesignError, read_design  # noqa: E402
from measure import as_json, measure  # noqa: E402


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        print(json.dumps(as_json(measure(read_design(Path(sys.argv[1])), LUCK))))
    except BadDesignError as error:
        sys.exit(f"cannot measure this: {error}")


if __name__ == "__main__":
    main()
