"""`playtester ready plan.toml`: whether the results that were kept pass the gates of the plan."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.errors import PlaytesterError

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 46


def _run(args: argparse.Namespace) -> int:
    from playtester.gates import ready
    from playtester.scheduler import read_plan

    file = Path(args.plan)
    playtests, words = read_plan(file)
    if "history" not in words:
        raise PlaytesterError(f"{file.name} keeps no results.", 'Add history = "history" at its top.')
    found = ready(playtests, words["history"], folder=file.parent)
    passed = sum(one.ready for one in found)
    if args.json:
        rows = [
            {"name": r.name, "ready": r.ready, "missing": r.missing, "runs": [k.run for k in r.plays]}
            for r in found
        ]
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        print(*found, sep="\n")
        print(f"\n{passed} of {len(found)} are ready.")
    return 0 if passed == len(found) else 1


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "ready", help="say whether the results of a plan pass its gates",
        description="Reads the results that `playtester schedule` kept, and says of each playtest of the "
        "plan whether it passes the plan's [gates], and if not, why. Plays nothing and costs nothing.",
        epilog="Ends with 0 if all are ready, 1 if one is not, 2 if the plan is wrong.",
    )  # fmt: skip
    parser.add_argument("plan", help="the file, such as plan.toml")
    parser.add_argument("--json", action="store_true", help="print it, for a program")
    parser.set_defaults(run=_run)
