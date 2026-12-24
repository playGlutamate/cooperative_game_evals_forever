"""For games made with Pygame. They need no change: see start/sitecustomize.py."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.settings import Settings

START = "playtester/adapters/pygame/start"
USES_PYGAME = re.compile(r"^\s*(import|from)\s+pygame\b", re.MULTILINE)
LOOP = re.compile(r"__main__|display\.(flip|update)\(")
USUAL_NAMES = ("main.py", "__main__.py", "game.py", "run.py", "app.py")
SETTINGS = """\
[game]
name = "{name}"
engine = "pygame"
# How you start the game yourself.
command = "COMMAND"
"""


def main_file(root: Path) -> str:
    """The file that most likely starts the game."""
    found = []
    for file in sorted(root.glob("*.py")):
        text = file.read_text(encoding="utf-8", errors="replace")
        if USES_PYGAME.search(text):
            found.append((file.name not in USUAL_NAMES, not LOOP.search(text), file.name))
    return min(found)[2] if found else "main.py"


def settings(root: Path) -> str:
    # the Python that has the game's packages
    runner = "uv run" if (root / "uv.lock").exists() else "python3"
    for folder in (".venv", "venv"):
        python = Path(folder, "Scripts/python.exe" if os.name == "nt" else "bin/python")
        if runner != "uv run" and (root / python).exists():
            runner = python.as_posix()
    return SETTINGS.replace("COMMAND", f"{runner} {main_file(root)}")


def environment(settings: Settings) -> dict[str, str]:
    from playtester.containers.box import LIBRARY

    if settings.container.use == "none":
        paths = [
            str(Path(__file__).parent / "start"),
            settings.game.env.get("PYTHONPATH") or os.environ.get("PYTHONPATH"),
        ]
    else:
        # our package is at a place of its own there
        paths = [f"{LIBRARY}/{START}", settings.game.env.get("PYTHONPATH")]
    return {
        "PYTHONPATH": (os.pathsep if settings.container.use == "none" else ":").join(filter(None, paths)),
        "PYTHONHASHSEED": "0",
        "PYGAME_HIDE_SUPPORT_PROMPT": "1",
    }
