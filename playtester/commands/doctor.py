"""`playtester doctor` is in playtester.doctor."""

from __future__ import annotations

from typing import TYPE_CHECKING

from playtester.commands import _later

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 20


def add_command(commands: Commands) -> None:
    _later.add(commands, "doctor", "playtester.doctor", "say what is missing, and how to fix it")
