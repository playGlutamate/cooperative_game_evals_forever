"""How a game looks before the first move, for its card in the gallery.

The game draws in a process of its own: somebody may still be writing it, so it can crash, hang or change at
any time, and the gallery must not.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

from core.probes import load_environment

ROOT = Path(__file__).resolve().parent.parent
TIME_LIMIT = 10


def first_look(environment: Path) -> bytes | None:
    """A PNG, or None if the game cannot draw itself. Drawn again whenever a file of the game changes."""
    return _draw(environment, last_change(environment))


def last_change(environment: Path) -> int:
    files = (f for f in environment.rglob("*") if f.is_file() and "__pycache__" not in f.parts)
    return max((f.stat().st_mtime_ns for f in files), default=0)


@lru_cache(maxsize=64)
def _draw(environment: Path, changed: int) -> bytes | None:
    with tempfile.TemporaryDirectory(prefix="cge-look-") as folder:
        picture = Path(folder) / "look.png"
        command = [sys.executable, "-m", "core.first_look", str(environment), str(picture)]
        settings = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            subprocess.run(command, cwd=ROOT, env=settings, capture_output=True, timeout=TIME_LIMIT)
        except subprocess.TimeoutExpired:
            return None
        return picture.read_bytes() if picture.is_file() else None


if __name__ == "__main__":
    game = load_environment(Path(sys.argv[1]))
    game.reset()
    Path(sys.argv[2]).write_bytes(game.render_png())
