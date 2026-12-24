"""One file for each group of things that `playtester doctor` looks at. A new file here is a new group.

A check has:

    TITLE = "Containers"
    ORDER = 30                                    # optional: its place in the list
    def needs(place: Place) -> list[Need]: ...

Report only what this game needs: for a game without a container, Docker is `optional` or not mentioned.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.settings import Settings


@dataclass(frozen=True, slots=True)
class Place:
    """Where the person is. Without readable settings, `problem` and `fix` say why."""

    folder: Path
    settings: Settings | None
    problem: str = ""
    fix: str = ""


@dataclass(frozen=True, slots=True)
class Need:
    """One thing that playtesting depends on. `fix` is the exact command, or what to do."""

    name: str
    ok: bool
    detail: str = ""
    fix: str = ""
    optional: bool = False
