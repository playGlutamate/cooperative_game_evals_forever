"""One file for each command. A new file here is a new command, and no other file changes.

A command has:

    ORDER = 30                                    # optional: its place in the list of commands
    def add_command(commands) -> None:            # what `add_subparsers()` returned
        parser = commands.add_parser("dance", help="one line for the list", description="what --help says first")
        parser.set_defaults(run=dance)            # dance(args: argparse.Namespace) -> int: 0 good, 1 not good

Raise `PlaytesterError(message, fix)` for whatever the person can mend. Import heavy or optional packages only
when the command runs: this file is also loaded to print the list.
"""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    Commands = argparse._SubParsersAction[argparse.ArgumentParser]
