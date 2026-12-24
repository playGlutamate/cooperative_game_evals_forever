"""`playtester conformance` is in playtester.conformance."""

from __future__ import annotations

from typing import TYPE_CHECKING

from playtester.commands import _later

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 70


def add_command(commands: Commands) -> None:
    _later.add(commands, "conformance", "playtester.conformance", "test whether a game speaks the protocol correctly")
