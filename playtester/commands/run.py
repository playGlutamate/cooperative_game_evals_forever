"""The flags of `playtester run`. The work is done in playtester.agents.run."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands

ORDER = 40
WAYS = (
    "random                 presses buttons at random: free, no account\n"
    "  idle                   only waits. A goal that it reaches is no goal\n"
    "  claude-haiku-5-5       a Claude model, with your login or ANTHROPIC_API_KEY\n"
    "  openai:<name>          OpenAI, or any server that speaks its API (OPENAI_BASE_URL)\n"
    "  script:<file>          the actions in a file, one on each line\n"
    "  replay:<run>           the actions of an earlier run, such as replay:last"
)
# The files of agents/personas. To read them here would load the pictures' package for every command.
KINDS = ("breaker", "colour-blind", "completionist", "first-timer", "impatient")


def _run(args: argparse.Namespace) -> int:
    from playtester.agents.run import command

    return command(args)


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "run", help="have an agent play your game, and write a report",
        description="Has an agent play your game, and writes a report. Who can play:\n  " + WAYS,
        epilog="Without flags, everything comes from playtester.toml. "
        "Ends with 0 if the playtest was made, 1 if the game crashed or hung, or if "
        "a replay differs, 2 if it could not be made, as with a model that used no tool at all, "
        "and 130 after Ctrl+C.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )  # fmt: skip
    add = parser.add_argument
    add("--agent", "--model", action="append", metavar="WHO", help="who plays: see above. In a shared game, "
        "repeat it for each seat, or give one for all")  # fmt: skip
    add("--mode", choices=("single", "multi", "co-op"), default="single",
        help="multi: several players in one game, each for themselves. co-op: with one goal")  # fmt: skip
    add("--player", action="append", metavar="KIND", help=f"what the player is like: {', '.join(KINDS)}, "
        "or your own .md or .txt file. Repeat it for several players")  # fmt: skip
    add("--feelings-when", choices=("during", "after"),
        help="ask an AI player how it feels while it plays (during), or only once it is done, so that "
        "nothing interrupts it on its way to the goal (after)")  # fmt: skip
    add(
        "--taste",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="an AI player also reflects aloud on what the game is like to play, while it goes for the goal",
    )
    add("--reflect-every", type=int, metavar="N", help="with --taste: actions between two questions (8)")
    add(
        "--goal",
        metavar="TEXT",
        help="what the player goes for, instead of what the game asks for. Or the name "
        "of a goal under [goals] in playtester.toml",
    )
    add("--ask", metavar="QUESTION", help="what you want to know. The report answers it first")
    add("--max-actions", type=int, metavar="N", help="for each player (60)")
    add("--max-minutes", type=float, metavar="N", help="for each player (15)")
    add("--max-cost", type=float, metavar="DOLLARS", help="for the whole run (1.00)")
    add(
        "--price",
        metavar="IN/OUT",
        help="dollars for a million tokens, for a model whose price we do not know",
    )
    add("--effort", metavar="LEVEL", help="how hard the model thinks, if it can choose: low, medium, high")
    add("--seed", type=int, metavar="N", help="the same game again, if the game can do that")
    add("--replay", action="store_true", default=None, help="play all actions again afterwards, without a "
        "model, and say whether the game came out the same. For games that promise it")  # fmt: skip
    add("--no-pictures", dest="pictures", action="store_false", default=None,
        help="take none, for a player that needs none")  # fmt: skip
    add("--parallel", type=int, metavar="N", help="how many play at the same time (4)")
    add("--out", metavar="FOLDER", help="where the report goes, instead of .playtester/runs/")
    add("--container", action="store_true", help="run the game in a container")
    add("--estimate", action="store_true", help="say what it may cost, and stop")
    add("--yes", "-y", action="store_true", help="agree to the cost without being asked")
    add("--settings", metavar="FILE", help="another playtester.toml")
    parser.set_defaults(run=_run)
