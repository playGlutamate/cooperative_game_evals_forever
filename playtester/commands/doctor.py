"""Say what is missing, and how to fix it"""

from __future__ import annotations

import argparse

from playtester.errors import PlaytesterError

SUMMARY = "Say what is missing, and how to fix it"
ORDER = 20


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Agent 1 fills this in."""


def run(args: argparse.Namespace) -> int:
    raise PlaytesterError("`playtester doctor` is not written yet")
