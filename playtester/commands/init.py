"""`playtester init` is in playtester.setup."""

from __future__ import annotations

from typing import TYPE_CHECKING

from playtester.commands import _later

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 10


def add_command(commands: Commands) -> None:
    _later.add(commands, "init", "playtester.setup", "set up this game's repository")
