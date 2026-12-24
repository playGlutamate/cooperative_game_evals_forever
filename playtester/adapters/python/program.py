"""What the adapters for whole programs in Python have in common: how the program is found and started."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.settings import Settings

START = "playtester/adapters/python/start"
USUAL_NAMES = ("main.py", "__main__.py", "game.py", "run.py", "app.py")
SETTINGS = """\
[game]
name = "{name}"
engine = "ENGINE"
# How you start the game yourself.
command = "COMMAND"
"""


def main_file(root: Path, uses: re.Pattern[str], loop: re.Pattern[str]) -> str:
    """The file that most likely starts the game: one that `uses` something, with a usual name or a `loop`."""
    found = []
    for file in sorted(root.glob("*.py")):
        text = file.read_text(encoding="utf-8", errors="replace")
        if uses.search(text):
            found.append((file.name not in USUAL_NAMES, not loop.search(text), file.name))
    return min(found)[2] if found else "main.py"


def settings_for(engine: str, root: Path, file: str) -> str:
    """playtester.toml, with the Python that has the game's packages."""
    runner = "python3"
    if (root / "uv.lock").exists():
        runner = "uv run"
    else:
        for folder in (".venv", "venv"):
            python = Path(folder, "Scripts/python.exe" if os.name == "nt" else "bin/python")
            if (root / python).exists():
                runner = python.as_posix()
    return SETTINGS.replace("ENGINE", engine).replace("COMMAND", f"{runner} {file}")


def environment_for(engine: str, settings: Settings) -> dict[str, str]:
    """The variables that load our adapter into the game's own Python."""
    from playtester.containers.box import LIBRARY

    own = settings.game.env.get("PYTHONPATH")
    if settings.container.use == "none":
        start, line = str(Path(__file__).parent / "start"), os.pathsep
        paths = [start, own or os.environ.get("PYTHONPATH")]
    else:
        # our package is at a place of its own there
        line, paths = ":", [f"{LIBRARY}/{START}", own]
    return {
        "PYTHONPATH": line.join(filter(None, paths)),
        "PYTHONHASHSEED": "0",
        "PYTHONUNBUFFERED": "1",
        "PLAYTESTER_ADAPTER": engine,
    }
