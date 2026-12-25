"""`playtester reality`: did past verdicts about films foretell what real viewers did?"""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 55


def _run(args: argparse.Namespace) -> int:
    from pathlib import Path

    from playtester.films import reality
    from playtester.films.asking import write_json

    files = reality.verdict_files([Path(name) for name in args.verdicts])
    found = reality.compare_with(files, reality.load_results(Path(args.results)), args.measure)
    print(reality.overview(found))
    if args.out:
        write_json(Path(args.out), found)
        print(f"\n{args.out}")
    return 0


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "reality",
        help="hold past verdicts about films against real numbers",
        description="Reads review.json and preference.json files and a CSV file with the real numbers of "
        "the films, and "
        "says how often the verdicts were right. Asks no model.",
    )
    parser.add_argument("verdicts", nargs="+", help="files, or folders to look through")
    parser.add_argument(
        "--results",
        required=True,
        metavar="CSV",
        help="a column `film` (file name or start of the sha256), and columns of numbers",
    )
    parser.add_argument(
        "--measure", required=True, metavar="COLUMN", help="which one, such as likes_per_view. More is better"
    )
    parser.add_argument("--out", metavar="FILE", help="write what was found as JSON too")
    parser.set_defaults(run=_run)
