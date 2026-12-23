"""Play from any folder: `uv run python <path to this file>`. The game itself is in `environment/`."""

import sys
from pathlib import Path

PAGE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in PAGE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(PAGE), str(PAGE.parent / "environment"), str(REPOSITORY)]

import carrot_count_sheep.__main__ as game  # noqa: E402
import carrot_page  # noqa: E402

if __name__ == "__main__":
    # The same command line, with this page in place of the plain one.
    game.serve = carrot_page.serve
    game.main()
