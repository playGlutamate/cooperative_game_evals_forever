"""For games made with Pygame. They need no change: see ../python/start/sitecustomize.py."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.adapters.python.program import environment_for, main_file, settings_for

if TYPE_CHECKING:
    from playtester.settings import Settings

USES = re.compile(r"^\s*(import|from)\s+pygame\b", re.MULTILINE)
LOOP = re.compile(r"__main__|display\.(flip|update)\(")


def settings(root: Path) -> str:
    return settings_for("pygame", root, main_file(root, USES, LOOP))


def environment(settings: Settings) -> dict[str, str]:
    return {**environment_for("pygame", settings), "PYGAME_HIDE_SUPPORT_PROMPT": "1"}
