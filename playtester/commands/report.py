"""`playtester report` is in playtester.report.command."""

from __future__ import annotations

from typing import TYPE_CHECKING

from playtester.commands import _later

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 50


def add_command(commands: Commands) -> None:
    _later.add(commands, "report", "playtester.report.command", "show the report of a run")
