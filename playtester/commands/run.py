"""Have an agent play your game, and write a report"""

from __future__ import annotations

import argparse

from playtester.errors import PlaytesterError

SUMMARY = "Have an agent play your game, and write a report"
ORDER = 40


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Agent 4 fills this in."""


def run(args: argparse.Namespace) -> int:
    raise PlaytesterError("`playtester run` is not written yet")
