"""`playtester schedule plan.toml`: many playtests at once."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.errors import PlaytesterError

if TYPE_CHECKING:
    from playtester.commands import Commands
    from playtester.scheduler import Result

ORDER = 45
EXAMPLE = """\
Plays every playtest of a plan, several at the same time. A plan looks like this:

  parallel = 4
  max_cost = 2.0                 # dollars, for all of them together
  history = "history"            # optional: keep a small file of each result here, to commit

  [[playtest]]
  game = "games/sheep"           # a folder with playtester.toml, or "module:Class" in Python
  agents = ["random"]

  [[playtest]]
  game = "games/duel"
  mode = "multi"                 # or "co-op": several players in one game. Otherwise "single"
  agents = ["claude-haiku-5-5", "random"]
  runs = 3
  max_actions = 80               # also: max_minutes, max_cost, ask, seed, players, name, container
"""


def _as_json(result: Result) -> dict[str, object]:
    return {
        "name": result.name, "mode": result.mode, "agents": result.agents, "run": result.run,
        "status": result.status, "stopped": result.stopped, "crashed": result.crashed,
        "replay": result.replay, "error": result.error,
        "problems": result.problems, "errors": result.errors,
        "enjoyment": result.enjoyment, "confusion": result.confusion, "feelings": result.feelings,
        "actions": result.report.actions if result.report is not None else 0,
        "unchanged_since": result.kept.began if result.kept is not None else None,
        "seconds": result.seconds, "cost": result.cost, "path": str(result.path) if result.path else None,
    }  # fmt: skip


def _agree(most: float, args: argparse.Namespace) -> None:
    if not most:
        return
    print(f"This plan has players that cost money: at most ${most:.2f} for all of them.", flush=True)
    if args.yes:
        return
    if not (sys.stdin and sys.stdin.isatty()):
        raise PlaytesterError("Nothing that costs money starts without a yes.", "Add --yes if you agree.")
    if input("Go on? [y/N] ").strip().lower() not in ("y", "yes"):
        raise PlaytesterError("Nothing was played, and nothing was spent.")


def _run(args: argparse.Namespace) -> int:
    from playtester.scheduler import most_cost, read_plan, schedule

    file = Path(args.plan)
    playtests, words = read_plan(file)
    if args.agent:
        playtests = [dataclasses.replace(one, agents=(args.agent,)) for one in playtests]
    parallel = args.parallel if args.parallel is not None else words.get("parallel", 4)
    max_cost = args.max_cost if args.max_cost is not None else words.get("max_cost", 1.0)
    history = words.get("history")
    if args.changed and history is None:
        raise PlaytesterError(f"{file.name} keeps no results.", 'Add history = "history" at its top.')
    known = file.parent / history if args.changed and history is not None else None
    _agree(most_cost(playtests, max_cost, file.parent, known), args)

    def tell(line: str) -> None:
        print(line, file=sys.stderr if args.json else sys.stdout, flush=True)

    results = schedule(
        playtests, parallel=parallel, max_cost=max_cost, folder=file.parent, history=history,
        only_changed=args.changed,
        on_done=lambda r: tell(str(r)),
        say=tell if args.verbose else None,
    )  # fmt: skip
    if args.json:
        print(json.dumps([_as_json(one) for one in results], ensure_ascii=False, indent=2))
    same = sum(one.kept is not None for one in results)
    failed = sum((one.report is None and one.kept is None) or bool(one.problems) for one in results)
    crashed = sum(one.crashed for one in results)
    made = len(results) - failed - same
    tell(f"\n{len(results)} playtests: {made} made, {crashed} with a crash, {failed} failed"
         f"{f', {same} unchanged and not played again' if same else ''}.")  # fmt: skip
    differs = sum(one.report is not None and one.report.differs for one in results)
    if differs:
        tell(f"{differs} of them came out differently when the same actions were played again.")
    return 2 if failed else 1 if crashed or differs else 0


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "schedule", help="play many playtests from a plan, several at once",
        description=EXAMPLE,
        epilog="Ends with 0 if all were made, 1 if a game crashed, hung or broke its promise "
        "of a replay, 2 if one could not be made, and 130 after Ctrl+C.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )  # fmt: skip
    parser.add_argument("plan", help="the file, such as plan.toml. Paths in it start at its folder")
    parser.add_argument("--agent", metavar="WHO", help="everybody is this one, such as random")
    parser.add_argument("--parallel", type=int, metavar="N", help="how many at the same time (4)")
    parser.add_argument("--max-cost", type=float, metavar="DOLLARS", help="for all of them together (1.00)")
    parser.add_argument("--changed", action="store_true", help="only what has no result yet in the plan's "
                        "`history` for this version of the game. Also goes on after a stop")  # fmt: skip
    parser.add_argument("--json", action="store_true", help="print the results as JSON")
    parser.add_argument("--verbose", "-v", action="store_true", help="print every step")
    parser.add_argument("--yes", "-y", action="store_true", help="agree to the cost without being asked")
    parser.set_defaults(run=_run)
