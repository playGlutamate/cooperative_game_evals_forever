"""The flags of `playtester report`. The work is done in playtester.report.command."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 50


def _run(args: argparse.Namespace) -> int:
    from playtester.report.command import command

    return command(args)


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "report", help="open the last report, or compare two runs",
        description="Opens the report of a run. With two runs, compares them, before and after a change.",
    )  # fmt: skip
    parser.add_argument(
        "first", metavar="run", nargs="?", default="last", help="its name or folder (the last one)"
    )
    parser.add_argument("after", nargs="?", help="a second run, to compare the first one with")
    parser.add_argument("--markdown", action="store_true", help="print it, for a pull request")
    parser.add_argument("--json", action="store_true", help="print it, for a program")
    parser.add_argument("--schema", action="store_true", help="print the JSON Schema of report.json")
    parser.add_argument("--no-open", action="store_true", help="only say where it is")
    parser.set_defaults(run=_run)
