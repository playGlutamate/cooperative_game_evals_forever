"""What `playtester review` and `playtester prefer` have in common on the command line."""

from __future__ import annotations

import argparse
import re
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.agents.interface import JsonObject, UsageError

if TYPE_CHECKING:
    from playtester.agents.personas import Persona
    from playtester.agents.prices import Estimate, Price
    from playtester.taste.criteria import Rubric

# Every command of `playtester` loads this file, so what it needs to do the work is imported further down.
FOLDER = "film-verdicts"


def add_flags(parser: argparse.ArgumentParser) -> None:
    add = parser.add_argument
    add(
        "--viewer",
        action="append",
        metavar="WHO",
        help="scroller, soft-spot, joke-lover, player, animator, or the "
        "path of a text file with one of your own. Can be given several times (all five)",
    )
    add("--criteria", metavar="FILE", help="a TOML file with your own criteria, as for `playtester judge`")
    add(
        "--by-hand",
        metavar="FOLDER",
        help="ask no model: write one task for each question into this new folder, for "
        "somebody who can look at pictures",
    )
    add("--read", metavar="FOLDER", help="check and add up the answers in a folder from --by-hand")
    add("--example", action="store_true", help="with --read: the answers are made up, so mark what comes out")
    add(
        "--model",
        metavar="WHO",
        help="who watches, or openai:<name> (the judge in playtester.toml, or "
        "claude-opus-5-6). It must see pictures",
    )
    add("--effort", default="", metavar="LEVEL", help="how hard it thinks: low, medium, high")
    add("--max-cost", type=float, default=2.0, metavar="DOLLARS", help="for all viewers together (2.00)")
    add("--price", metavar="IN/OUT", help="dollars for a million tokens, if we do not know the price")
    add("--out", metavar="FOLDER", help=f"where the verdict and the pictures go ({FOLDER}/<name>)")
    add("--estimate", action="store_true", help="say what it may cost, and stop")
    add("--yes", "-y", action="store_true", help="agree to the cost without being asked")


def check(args: argparse.Namespace, films: int, wanted: int) -> None:
    if args.read and (films or args.by_hand):
        raise UsageError("--read takes a folder and no film", "the folder knows which films it is about")
    if not args.read and films != wanted:
        raise UsageError(f"name {'one film' if wanted == 1 else 'two films'}, or a folder with --read")
    if args.example and not args.read:
        raise UsageError("--example goes with --read")
    if not args.max_cost > 0:
        raise UsageError("--max-cost must be more than 0")


def panel(args: argparse.Namespace) -> tuple[Persona, ...]:
    from playtester.films import viewers

    return viewers.panel(tuple(args.viewer or ()))


def rubric(args: argparse.Namespace) -> Rubric:
    from playtester.films.rubric import FILM_RUBRIC
    from playtester.taste.rubric import load_rubric

    return load_rubric(Path(args.criteria) if args.criteria else None, FILM_RUBRIC)


def out(args: argparse.Namespace, name: str) -> Path:
    return (
        Path(args.out) if args.out else Path(FOLDER) / (re.sub(r"[^\w.-]+", "-", name).strip(".-") or "film")
    )


def agreed(args: argparse.Namespace, expected: Callable[[Price], Estimate]) -> Price | None:
    """Says what it may cost and asks. Raises UsageError without a yes."""
    from playtester.agents.prices import money, parse_price
    from playtester.agents.run import _agree
    from playtester.films.asking import reader_of

    given = parse_price(args.price) if args.price else None
    reader = reader_of(args.model or "", given)
    cost = expected(reader.price) if reader.price else None
    if cost is not None and not cost.high:
        print("This costs nothing.")
        return given
    if cost is None:
        offer = "We do not know the price of this model, so there is no estimate."
    else:
        offer = f"{reader.model} watches. Estimated cost: {money(cost.low)} to {money(cost.high)}."
    if args.estimate:
        print(offer)
        return given
    if cost is not None and cost.low > args.max_cost:
        raise UsageError(f"{offer} That is more than {money(args.max_cost)}", "raise it with --max-cost")
    if not _agree(args)(offer):
        raise UsageError("nobody watched, and nothing was spent")
    return given


def packet_written(made: list[Path], folder: Path, command: str) -> int:
    print(f"{len(made)} tasks in {folder}. Nobody was asked yet. Each folder holds an ASK.md and pictures.")
    print(
        "Give each one to a fresh session that can look at pictures. It writes answer.json beside them. Then:"
    )
    print(f"playtester {command} --read {folder}")
    return 0


def print_verdict(made: JsonObject, text: str, file: Path) -> int:
    print(f"\n{text}\n\n{file}")
    return 1 if made["missing"] else 0
