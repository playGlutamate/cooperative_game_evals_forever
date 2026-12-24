"""Set up this game's repository"""

from __future__ import annotations

import argparse

from playtester.errors import PlaytesterError

SUMMARY = "Set up this game's repository"
ORDER = 10


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Agent 1 fills this in."""


def run(args: argparse.Namespace) -> int:
    raise PlaytesterError("`playtester init` is not written yet")
