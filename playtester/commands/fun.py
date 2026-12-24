"""The flags of `playtester fun`. The work is done in playtester.taste.cycle."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 35


def _run(args: argparse.Namespace) -> int:
    from playtester.taste.cycle import command

    return command(args)


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "fun", help="play, judge and suggest improvements, all in one",
        description="Finds out what is fun in your game and what to improve. Sets it up if needed, starts "
        "it, has an agent play and think aloud, has a second agent read all its thoughts, and a third "
        "suggest changes to the game's code. It says once what all of this may cost, and asks.",
        epilog="If a step fails, the same command goes on from there, and pays for nothing twice. "
        "What a model says about itself is not a measure of fun.",
    )  # fmt: skip
    add = parser.add_argument
    add("folder", nargs="?", default=".", help="where the game is (default: here)")
    add("--length", choices=("short", "long"), default="short", help="short: up to 5 minutes of play. "
        "long: up to 30. The goal of each stands under [goals] in playtester.toml (short)")  # fmt: skip
    add("--goal", metavar="NAME", help="a goal of your own, from [goals.NAME] in playtester.toml")
    add("--no-improve", dest="improve", action="store_false", help="stop after the judge: no suggestions, "
        "which are the dearest step")  # fmt: skip
    add("--agent", "--model", metavar="WHO", help="the model that plays, as in `playtester run` "
        "(the one in playtester.toml, or claude-haiku-5-5)")  # fmt: skip
    add("--judge", metavar="WHO", help="the model that judges and suggests, such as openai:<name> "
        "(the one under [judge] in playtester.toml, or claude-opus-5-6)")  # fmt: skip
    add(
        "--price",
        metavar="IN/OUT",
        help="for openai:<name>: dollars for a million tokens in and out, or free",
    )
    add("--max-cost", type=float, metavar="DOLLARS", help="for all steps together")
    add("--new", action="store_true", help="play again, even if the last playtest was not finished")
    add("--estimate", action="store_true", help="say what it may cost, and stop")
    add("--yes", "-y", action="store_true", help="agree to the cost, and to the files of `init`")
    parser.set_defaults(run=_run)
