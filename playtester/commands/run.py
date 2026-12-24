"""`playtester run` is in playtester.agents.run."""

from __future__ import annotations

from typing import TYPE_CHECKING

from playtester.commands import _later

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 40


def add_command(commands: Commands) -> None:
    _later.add(commands, "run", "playtester.agents.run", "have an agent play your game, and write a report")
