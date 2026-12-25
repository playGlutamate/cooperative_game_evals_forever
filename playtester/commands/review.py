"""`playtester review`: a panel of viewers sees a film and says what it felt, and when."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 53


def _run(args: argparse.Namespace) -> int:
    from pathlib import Path

    from playtester.films import critic, flags

    flags.check(args, len(args.film), 1)
    if args.read:
        folder = Path(args.read)
        made = critic.read_packet(folder, example=args.example)
        return flags.print_verdict(made, critic.overview(made), folder / critic.REVIEW_FILE)
    film, viewers, rubric = Path(args.film[0]), flags.panel(args), flags.rubric(args)
    if args.by_hand:
        folder = Path(args.by_hand)
        return flags.packet_written(critic.write_packet(film, folder, viewers, rubric), folder, "review")
    price = flags.agreed(args, lambda price: critic.expected_cost(film, viewers, rubric, price))
    if args.estimate:
        return 0
    out = flags.out(args, film.stem)
    made = critic.review(
        film,
        out,
        viewers,
        model=args.model or "",
        price=price,
        rubric=rubric,
        effort=args.effort,
        max_cost=args.max_cost,
        say=lambda line: print(line, flush=True),
    )
    return flags.print_verdict(made, critic.overview(made), out / critic.REVIEW_FILE)


def add_command(commands: Commands) -> None:
    from playtester.films.flags import add_flags

    parser = commands.add_parser(
        "review",
        help="have a panel of viewers see a film, and say where it lost them",
        description="Viewers with different tastes see a film picture by picture and say what they felt, "
        "at which "
        "second they would have swiped away, and what they understood. All of them are one model in "
        "several roles, "
        "which does not hear the sound. Writes review.json. To choose between two films, use `playtester "
        "prefer`.",
    )
    parser.add_argument("film", nargs="*", help="a video file")
    add_flags(parser)
    parser.set_defaults(run=_run)
