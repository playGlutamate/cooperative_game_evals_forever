"""`playtester mcp` is in playtester.agents.mcp."""

from __future__ import annotations

from typing import TYPE_CHECKING

from playtester.commands import _later

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 60


def add_command(commands: Commands) -> None:
    _later.add(commands, "mcp", "playtester.agents.mcp", "offer your game to any agent that speaks MCP")
