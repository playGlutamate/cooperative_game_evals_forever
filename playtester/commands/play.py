"""Play your game yourself, from the terminal"""

from __future__ import annotations

import argparse

from playtester.errors import PlaytesterError

SUMMARY = "Play your game yourself, from the terminal"
ORDER = 30


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Agent 2 fills this in."""


def run(args: argparse.Namespace) -> int:
    raise PlaytesterError("`playtester play` is not written yet")
