"""Play from any folder: `uv run python <path to this file>`. Puts the imports in place, then runs the CLI."""

import sys
from pathlib import Path

ENVIRONMENT = Path(__file__).resolve().parent
REPOSITORY = next(p for p in ENVIRONMENT.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(ENVIRONMENT), str(REPOSITORY)]

from carrot_count_sheep.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()
