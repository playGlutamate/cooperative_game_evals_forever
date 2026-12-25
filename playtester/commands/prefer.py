"""`playtester prefer`: which of two films do viewers prefer? Blind, both ways round. See films/compare.py."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 54


def _run(args: argparse.Namespace) -> int:
    from pathlib import Path

    from playtester.films import compare, flags

    flags.check(args, len(args.film), 2)
    if args.read:
        folder = Path(args.read)
        made = compare.read_packet(folder, example=args.example)
        return flags.print_verdict(made, compare.overview(made), folder / compare.PREFERENCE_FILE)
    films = (Path(args.film[0]), Path(args.film[1]))
    viewers, rubric = flags.panel(args), flags.rubric(args)
    if args.by_hand:
        folder = Path(args.by_hand)
        made_folders = compare.write_packet(
            films, folder, viewers, rounds=args.rounds, seed=args.seed, rubric=rubric
        )
        return flags.packet_written(made_folders, folder, "prefer")
    price = flags.agreed(
        args, lambda price: compare.expected_cost(films, viewers, args.rounds, rubric, price)
    )
    if args.estimate:
        return 0
    out = flags.out(args, f"{films[0].stem}-or-{films[1].stem}")
    made = compare.prefer(
        films,
        out,
        viewers,
        rounds=args.rounds,
        seed=args.seed,
        model=args.model or "",
        price=price,
        rubric=rubric,
        effort=args.effort,
        max_cost=args.max_cost,
        say=lambda line: print(line, flush=True),
    )
    return flags.print_verdict(made, compare.overview(made), out / compare.PREFERENCE_FILE)


def add_command(commands: Commands) -> None:
    from playtester.films.flags import add_flags

    parser = commands.add_parser(
        "prefer",
        help="have viewers choose between two films, blind and both ways round",
        description="Every viewer sees both films without their names and chooses one or neither, then "
        "again with the "
        "films changed round. Only the same answer both times counts. Writes preference.json.",
    )
    parser.add_argument("film", nargs="*", help="two video files")
    parser.add_argument(
        "--rounds", type=int, default=1, metavar="N", help="ask every viewer so many times both ways (1)"
    )
    parser.add_argument("--seed", type=int, metavar="N", help="for the same shuffled order again")
    add_flags(parser)
    parser.set_defaults(run=_run)
