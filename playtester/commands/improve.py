"""The flags of `playtester improve`. The work is done in playtester.taste.improve."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from playtester.commands import Commands

ORDER = 46


def _run(args: argparse.Namespace) -> int:
    from pathlib import Path

    from playtester.agents.interface import UsageError
    from playtester.agents.prices import money, parse_price
    from playtester.agents.run import _agree
    from playtester.agents.scripted import find_run
    from playtester.settings import find_settings, load_settings
    from playtester.taste.contract import IMPROVEMENTS_FILE
    from playtester.taste.improve import MARKDOWN_FILE, MODEL, expected_cost, improve, price_of
    from playtester.taste.judge import reader_of

    if not args.max_cost > 0:
        raise UsageError("max_cost must be more than 0")
    found = find_settings()
    root = found.parent if found else Path()
    runs = [find_run(name, root) for name in args.runs or ["last"]]
    if args.game:
        game = Path(args.game)
        if not game.is_dir():
            raise UsageError(f"there is no folder {game}")
    elif found:
        game = _game_folder(root, load_settings(found).folder)
    else:
        raise UsageError("where is the game's code?", "name its folder with --game")

    args.model, _ = reader_of(runs[-1], args.model or "", MODEL)
    price = price_of(args.model, parse_price(args.price) if args.price else None)
    if price is None:
        cost = f"We do not know what {args.model} costs. It ends at {money(args.max_cost)}."
    elif price.free:
        cost = "This costs nothing."
    else:
        guess = expected_cost(runs, price)
        low, high = (money(min(one, args.max_cost)) for one in (guess.low, guess.high))
        cost = (
            f"{args.model} reads {len(runs)} run{'s' * (len(runs) != 1)} and the game's code. "
            f"An estimate: {low} to {high}. It ends at {money(args.max_cost)}. "
            "The files that it reads go to the model's server."
        )
    if args.estimate:
        print(cost)
        return 0
    if price is not None and price.free:
        print(cost, flush=True)
    elif not _agree(args)(cost):
        raise UsageError("nothing was asked, and nothing was spent")

    improvements = improve(
        runs, game, args.model, effort=args.effort or "", price=price, max_cost=args.max_cost
    )
    here = runs[-1]
    print(f"\n{len(improvements)} improvement{'s' * (len(improvements) != 1)} to the game")
    for number, one in enumerate(improvements, 1):
        print(f"{number}. {one.title} ({one.effort}: {', '.join(one.files)})")
    print(f"\n{(here / MARKDOWN_FILE).resolve()}\n{(here / IMPROVEMENTS_FILE).resolve()}")
    return 0


def _game_folder(root: Path, folder: Path) -> Path:
    """The folder of playtester.toml, unless the game lies outside of it."""
    return root if folder.is_relative_to(root) else folder


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "improve", help="say what to change in the game, after a judged run",
        description="A feedback agent reads what the players felt and the game's code, and proposes changes "
        "to the game. It can only read, and changes nothing. Needs `playtester judge` first.",
    )  # fmt: skip
    add = parser.add_argument
    add("runs", metavar="run", nargs="*", help="its name or folder (the last one). Several of one game "
        "count together, and the answer is written into the last")  # fmt: skip
    add(
        "--model",
        metavar="WHO",
        help="as for `run --agent` (the one under [judge] in playtester.toml, or claude-opus-5-6)",
    )
    add("--game", metavar="FOLDER", help="the game's code, if it is not where playtester.toml is")
    add("--max-cost", type=float, default=3.0, metavar="DOLLARS", help="(3.00)")
    add("--price", metavar="IN/OUT", help="dollars for a million tokens, if we do not know the model's price")
    add("--effort", metavar="LEVEL", help="how hard the model thinks, if it can choose: low, medium, high")
    add("--estimate", action="store_true", help="say what it may cost, and stop")
    add("--yes", "-y", action="store_true", help="agree to the cost without being asked")
    parser.set_defaults(run=_run)
