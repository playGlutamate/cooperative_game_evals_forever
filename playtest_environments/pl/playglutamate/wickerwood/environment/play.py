"""Play in the terminal: `uv run python <path to this file>`, from any folder."""

import sys
from pathlib import Path

ENVIRONMENT = Path(__file__).resolve().parent
REPOSITORY = next(p for p in ENVIRONMENT.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(ENVIRONMENT), str(REPOSITORY)]

from wickerwood.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()
