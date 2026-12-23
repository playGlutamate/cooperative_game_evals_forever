"""Play from any folder: `uv run python <path to this file>`. The game's own page, and a level each day."""

import sys
from pathlib import Path

PAGE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in PAGE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(PAGE), str(PAGE.parent / "environment"), str(REPOSITORY)]

from perihelion import __main__ as game  # noqa: E402
from perihelion_page import serve  # noqa: E402

if __name__ == "__main__":
    game.serve = serve
    game.main()
