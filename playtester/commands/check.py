"""`playtester check`: can each goal be reached, and not by doing nothing?"""

from __future__ import annotations

import argparse
import json
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 42


def _run(args: argparse.Namespace) -> int:
    from playtester.settings import load_settings
    from playtester.solutions import check

    def tell(line: object) -> None:
        print(line, file=sys.stderr if args.json else sys.stdout, flush=True)

    found = check(load_settings(args.settings), args.goal, parallel=args.parallel, say=tell)
    if args.json:
        print(json.dumps([one.to_json() for one in found], ensure_ascii=False, indent=2))
    wrong = sum(not one.ok for one in found)
    tell(f"\n{wrong} of {len(found)} went wrong." if wrong else f"\nAll {len(found)} are as they should be.")
    return 1 if wrong else 0


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "check",
        help="play your solutions, which must win, and idly, which must not",
        description="Plays the `solution` of each goal in playtester.toml, which must win, and then a player "
        "who only waits, who must not. Needs no model and costs nothing.",
        epilog="Ends with 0 if all is well, 1 if something went wrong, and 2 if there was nothing to check.",
    )
    parser.add_argument("--goal", action="append", metavar="NAME", help="only this one. Can be repeated")
    parser.add_argument("--parallel", type=int, default=4, metavar="N", help="how many at the same time (4)")
    parser.add_argument("--json", action="store_true", help="print the results as JSON, with their reports")
    parser.add_argument("--settings", metavar="FILE", help="another playtester.toml")
    parser.set_defaults(run=_run)
