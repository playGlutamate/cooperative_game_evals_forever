"""How a command is started. Standard library only: the screen driver uses this in a container too."""

from __future__ import annotations

import shutil
import sys
from collections.abc import Sequence


def startable(command: Sequence[str], path: str | None = None) -> list[str]:
    """On Windows, `npm` is a file npm.cmd, and Python by itself starts only what ends in .exe."""
    if sys.platform != "win32" or not command:
        return list(command)
    return [shutil.which(command[0], path=path) or command[0], *command[1:]]
