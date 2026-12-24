"""`playtester judge`: another agent reads a run and marks where the player felt something."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 42


def _run(args: argparse.Namespace) -> int:
    from playtester.agents.interface import UsageError
    from playtester.agents.prices import money, parse_price
    from playtester.agents.scripted import find_run
    from playtester.settings import JudgeSettings, find_settings, load_settings
    from playtester.taste.judge import estimate_run, judge, overview, reader_of
    from playtester.taste.rubric import load_rubric

    found = find_settings()
    folder = find_run(args.first, found.parent if found else Path())
    own = load_settings(found).judge if found else JudgeSettings()
    pictures = own.pictures if args.pictures is None else args.pictures
    if pictures < 0:
        raise UsageError("--pictures must be 0 or more")
    if args.criteria:
        rubric = load_rubric(Path(args.criteria))
    else:
        rubric = load_rubric(found.parent / own.criteria if found and own.criteria else None)
    model = reader_of(folder, args.model or "")[0]
    price = parse_price(args.price) if args.price else None
    expected = estimate_run(folder, model, price, pictures)
    free = expected is not None and not expected.high
    if expected is None:
        print("We do not know the price of this model, so there is no estimate.")
    elif free:
        print("This costs nothing.")
    else:
        low, high = money(expected.low), money(expected.high)
        print(f"{model} reads {folder.name}. Estimated cost: {low} to {high}.")
    if args.estimate:
        return 0
    if not free and not args.yes:
        if not (sys.stdin and sys.stdin.isatty()):
            raise UsageError("nothing that costs money starts without a yes", "add --yes if you agree")
        if input("Go on? [y/N] ").strip().lower() not in ("y", "yes"):
            raise UsageError("nothing was judged, and nothing was spent")
    out = Path(args.out) if args.out else None
    taste = judge(folder, model, price=price, effort=args.effort, max_cost=args.max_cost, out=out,
                  pictures=pictures, rubric=rubric, say=lambda line: print(line, flush=True))  # fmt: skip
    print(f"\n{overview(taste)}\n\n{(out or folder) / 'taste.json'}")
    return 0


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "judge", help="have another agent mark what the player felt, and where",
        description="Another agent reads a whole run and marks where the player was curious, pleased, "
        "confused, bored and so on, each with the player's own words. Then it judges the criteria of taste. "
        "Writes taste.json into the folder of the run.",
    )  # fmt: skip
    add = parser.add_argument
    add("first", metavar="run", nargs="?", default="last", help="its name or folder (the last one)")
    add("--model", metavar="WHO", help="who judges, or openai:<name> (the one in playtester.toml, or "
        "claude-opus-5-6)")  # fmt: skip
    add("--pictures", type=int, metavar="N",
        help="let it see at most so many of the pictures that the player saw (0)")  # fmt: skip
    add("--criteria", metavar="FILE", help="a TOML file with the criteria of your own game")
    add("--effort", default="", metavar="LEVEL", help="how hard it thinks: low, medium, high")
    add("--max-cost", type=float, default=2.0, metavar="DOLLARS", help="for the whole reading (2.00)")
    add("--price", metavar="IN/OUT", help="dollars for a million tokens, if we do not know the price")
    add("--out", metavar="FOLDER", help="where taste.json goes, instead of the folder of the run")
    add("--estimate", action="store_true", help="say what it may cost, and stop")
    add("--yes", "-y", action="store_true", help="agree to the cost without being asked")
    parser.set_defaults(run=_run)
