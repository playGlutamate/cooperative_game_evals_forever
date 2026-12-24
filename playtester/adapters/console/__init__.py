"""For games in Python that talk to the player with print() and input(). They need no change."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.adapters.python.program import environment_for, main_file, settings_for

if TYPE_CHECKING:
    from playtester.settings import Settings

USES = re.compile(r"\binput\s*\(")
LOOP = re.compile(r"__main__|^while\b", re.MULTILINE)


def settings(root: Path) -> str:
    return settings_for("console", root, main_file(root, USES, LOOP))


def environment(settings: Settings) -> dict[str, str]:
    return environment_for("console", settings)
