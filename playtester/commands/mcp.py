"""Offer your game to any agent that speaks MCP"""

from __future__ import annotations

import argparse

from playtester.errors import PlaytesterError

SUMMARY = "Offer your game to any agent that speaks MCP"
ORDER = 60


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Agent 4 fills this in."""


def run(args: argparse.Namespace) -> int:
    raise PlaytesterError("`playtester mcp` is not written yet")
