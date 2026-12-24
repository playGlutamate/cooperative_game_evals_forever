"""The words of a command, as the system can start them."""

from __future__ import annotations

import shutil
import sys
from collections.abc import Sequence


def startable(command: Sequence[str], path: str | None = None) -> list[str]:
    """On Windows, `npm`, `npx` and many others are files that end with .cmd. A shell finds them by their
    short name, but a program that starts them must give the whole one. `path` is the PATH to look in."""
    words = list(command)
    if sys.platform == "win32" and words:
        found = shutil.which(words[0], path=path)
        if found and found.lower().endswith((".cmd", ".bat")):
            words[0] = found
    return words
