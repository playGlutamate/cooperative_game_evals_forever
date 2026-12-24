"""Show the report of a run"""

from __future__ import annotations

import argparse

from playtester.errors import PlaytesterError

SUMMARY = "Show the report of a run"
ORDER = 50


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Agent 4 fills this in."""


def run(args: argparse.Namespace) -> int:
    raise PlaytesterError("`playtester report` is not written yet")
