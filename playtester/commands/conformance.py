"""Test whether a game speaks the protocol correctly"""

from __future__ import annotations

import argparse

from playtester.errors import PlaytesterError

SUMMARY = "Test whether a game speaks the protocol correctly"
ORDER = 70


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Agent 2 fills this in."""


def run(args: argparse.Namespace) -> int:
    raise PlaytesterError("`playtester conformance` is not written yet")
