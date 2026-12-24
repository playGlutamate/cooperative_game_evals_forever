"""Stands in for a command whose module is not there yet. It goes away when the last one is."""

from __future__ import annotations

import argparse
import importlib
from typing import TYPE_CHECKING

from playtester.errors import PlaytesterError

if TYPE_CHECKING:
    from playtester.commands import Commands


def add(commands: Commands, name: str, module: str, summary: str) -> None:
    try:
        found = importlib.import_module(module)
    except ModuleNotFoundError as error:
        if error.name is None or not f"{module}.".startswith(f"{error.name}."):
            raise
    else:
        found.add_command(commands)
        return

    def run(args: argparse.Namespace) -> int:
        raise PlaytesterError(f"`playtester {name}` is not written yet.")

    commands.add_parser(name, help=summary).set_defaults(run=run)
