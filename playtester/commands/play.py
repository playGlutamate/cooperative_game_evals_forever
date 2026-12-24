"""`playtester play` is in playtester.play."""

from __future__ import annotations

from typing import TYPE_CHECKING

from playtester.commands import _later

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 30


def add_command(commands: Commands) -> None:
    _later.add(commands, "play", "playtester.play", "play your game yourself, from the terminal")
