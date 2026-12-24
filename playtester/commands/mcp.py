"""The flags of `playtester mcp`. The work is done in playtester.agents.mcp."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 60


def _run(args: argparse.Namespace) -> int:
    from playtester.agents.mcp import command

    return command(args)


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "mcp", help="offer your game to any agent that speaks MCP",
        description="Speaks MCP over standard input and output, so that your own agent can play the game.\n"
        "Your agent starts this command itself. For example:\n\n"
        "  claude mcp add playtester -- playtester mcp\n"
        "  codex mcp add playtester -- playtester mcp\n"
        "  gemini mcp add playtester playtester mcp\n\n"
        "Then say: Playtest my game and tell me what confused you.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )  # fmt: skip
    parser.add_argument("--max-actions", type=int, metavar="N", help="for one playtest (60)")
    parser.add_argument("--max-minutes", type=float, metavar="N", help="for one playtest (15)")
    parser.add_argument(
        "--segment", metavar="NAME", help="only this part of the game: see [segments] in the README"
    )
    parser.add_argument("--settings", metavar="FILE", help="another playtester.toml")
    parser.set_defaults(run=_run)
