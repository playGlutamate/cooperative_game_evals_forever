"""`playtester fun`: set up, start, play, judge, improve.

Every paid step leaves a file in the folder of the run. Whoever types the same command again after a failure
goes on behind the last file that is there.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import json
import shlex
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from playtester.agents.answering import refuse_others
from playtester.agents.prices import Estimate, Price, money, parse_price
from playtester.agents.record import RUNS, TRANSCRIPT
from playtester.errors import PlaytesterError
from playtester.settings import Settings, find_settings, load_settings
from playtester.taste.contract import IMPROVEMENTS_FILE, TASTE_FILE
from playtester.taste.lengths import ANY_GOAL, LENGTHS, Length, go_on

PLAYER, JUDGE = "claude-haiku-5-5", "claude-opus-5-6"
TALKS = 1.6  # thinking aloud takes more words than the estimate of `run` counts. Rough, and rather too high
STATE = "fun.json"  # in the folder of a run whose playing is done
LIMITS = {"actions": "max_actions", "minutes": "max_minutes", "max_cost": "max_cost"}  # of a named goal
NO_OPINION = ("random", "idle", "script:", "replay:")


@dataclass(frozen=True, slots=True)
class Start:
    """One `playtester fun`, before it does anything."""

    settings: Settings
    length: Length
    agent: str
    judge: str  # who judges, and suggests improvements
    goal: str
    own_goal: bool  # the game's own, from [goals]
    folder: Path  # of the run
    played: bool  # an earlier start got that far
    max_cost: float | None  # dollars for all that is left to do
    price: str  # of a model that is not Claude, as in 2.50/10
    goal_name: str = ""  # in playtester.toml, if it has one there
    improve: bool = True  # whether to ask for improvements after the judgement

    @property
    def judged(self) -> bool:
        return (self.folder / TASTE_FILE).is_file()

    @property
    def improved(self) -> bool:
        return (self.folder / IMPROVEMENTS_FILE).is_file()


def limits(start: Start) -> dict[str, float]:
    """The most dollars that each step may cost which is still to do."""
    left = {} if start.played else {"run": start.length.max_cost}
    if not start.judged:
        left["judge"] = start.length.judge_cost
    if start.improve:
        left["improve"] = start.length.improve_cost
    whole = sum(left.values())
    share = min(1.0, start.max_cost / whole) if start.max_cost is not None and whole else 1.0
    return {step: most * share for step, most in left.items()}


def call(name: str, *words: str) -> int:
    """Another command of ours, as if a person had typed it. Its errors come through."""
    from playtester.cli import build_parser

    args = build_parser(name).parse_args([name, *words])
    return int(args.run(args) or 0)


def unfinished(root: Path, length: str, agent: str, last_file: str = IMPROVEMENTS_FILE) -> Path | None:
    """The last playtest, if it was one like this, has been played, and still lacks a later step."""
    runs = sorted(path.parent for path in (root / RUNS).glob(f"*/{TRANSCRIPT}"))
    if not runs:
        return None
    last = runs[-1]
    try:
        state = json.loads((last / STATE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    same = (state.get("length"), state.get("agent")) == (length, agent)
    return last if same and not (last / last_file).is_file() else None


def _new(runs: Path, name: str) -> Path:
    """Not made yet: `run` makes it, once the game has started and the cost is agreed."""
    stem = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S") + f"-{name}"
    folder = runs / stem
    number = 2
    while folder.exists():
        folder = runs / f"{stem}-{number}"
        number += 1
    return folder


def begin(settings: Settings, args: argparse.Namespace) -> Start:
    agent = args.agent or settings.agent.model or PLAYER
    if agent.startswith(NO_OPINION):
        raise PlaytesterError(f"{agent} has no opinion about a game.", f"Name a model: --agent {PLAYER}")
    judge = args.judge or settings.judge.model or JUDGE
    refuse_others(agent, settings.agent.allowed, "agent")
    refuse_others(judge, settings.judge.allowed, "judge")
    if args.max_cost is not None and not args.max_cost > 0:
        raise PlaytesterError("--max-cost must be more than 0.")
    if len(settings.game.players) > 1:
        raise PlaytesterError(
            "`playtester fun` is for a game that one player can play.",
            "For several, take its steps one by one: playtester run --taste --mode co-op (or multi), "
            "playtester judge, playtester improve",
        )
    length = LENGTHS[args.length]
    goal_name = ""
    if args.goal:
        settings, own, goal_name = settings.for_goal(args.goal)
        if not goal_name:
            raise PlaytesterError(
                f"There is no goal `{args.goal}` in playtester.toml.",
                f'Write it there: [goals.first_steps], and under it text = "{args.goal}"',
            )
        # What the goal does not limit itself, the length does.
        given = {ours: getattr(settings.agent, theirs) for ours, theirs in LIMITS.items()
                 if getattr(settings.named_goals[goal_name], theirs) is not None}  # fmt: skip
        length = dataclasses.replace(length, name=goal_name, **given)
        own = own or "whatever the game itself asks for."  # The player is not told even that.
    else:
        own = str(getattr(settings.goals, length.name)).strip()
    goal = own or ANY_GOAL[length.name]
    earlier = (
        None
        if args.new
        else unfinished(settings.root, length.name, agent, IMPROVEMENTS_FILE if args.improve else TASTE_FILE)
    )
    folder = earlier or _new(settings.root / RUNS, f"fun-{length.name}")
    return Start(
        settings, length, agent, judge, goal, bool(own), folder,
        earlier is not None, args.max_cost, args.price or "", goal_name, args.improve,
    )  # fmt: skip


def capped(guess: Estimate, limit: float) -> Estimate:
    return Estimate(min(guess.low, limit), min(guess.high, limit))


def offer(start: Start) -> str:
    """What the steps that are left may cost, in one paragraph."""
    from playtester.agents.run import offer as offer_of_run
    from playtester.agents.run import open_with, plan_from
    from playtester.taste.improve import estimate as improving
    from playtester.taste.improve import price_of
    from playtester.taste.judge import estimate as judging

    parts: list[str] = []
    most = limits(start)
    given_price = parse_price(start.price) if start.price else None
    price = price_of(start.judge, given_price)
    actions, pictures = start.length.actions, start.settings.judge.pictures
    after: dict[str, Callable[[Price], Estimate]] = {
        "judge": lambda price: judging(actions, price, pictures),
        "improve": lambda price: improving(actions, price),
    }
    guesses: list[Estimate | None] = [
        capped(ask(price), limit) if price is not None else None
        for step, limit in most.items() if (ask := after.get(step))
    ]  # fmt: skip
    if not start.played:
        length = start.length
        given = {"agent": start.agent, "max_actions": length.actions, "max_minutes": length.minutes,
                 "max_cost": most["run"], "price": given_price}  # fmt: skip
        plan = plan_from(start.settings.agent, start.settings.root, given)
        _, guess = offer_of_run(plan, open_with(start.settings))
        guesses.append(guess and capped(Estimate(guess.low, guess.high * TALKS), most["run"]))
        parts.append(f"{start.agent} plays at most {length.minutes:g} minutes and {length.actions} actions")
    if not start.judged:
        parts.append(f"{start.judge} judges its thoughts{' and pictures' if pictures else ''}")
    if start.improve:
        parts.append(f"{start.judge} reads your code and suggests changes")
    known = [guess for guess in guesses if guess is not None]
    if len(known) == len(guesses):
        total = sum(known, Estimate(0, 0))
        cost = f"Estimated cost of all of it: {money(total.low)} to {money(total.high)}. "
        cost += f"It stops at {money(sum(most.values()))} (--max-cost)."
    else:
        cost = "We do not know the price of every model here, so there is no estimate."
    return (
        f"{', '.join(parts)}. {cost} With a Claude plan it counts toward the plan's limits, not in dollars. "
        "Pictures and words of the game go to these models"
        + (", and the feedback agent reads the game's files." if start.improve else ".")
    )


def agreed(*, yes: bool) -> bool:
    if yes:
        return True
    if not (sys.stdin and sys.stdin.isatty()):
        raise PlaytesterError(
            "Nothing that costs money starts without a yes.", "Add --yes if the person who pays agrees."
        )
    return input("Go on? [y/N] ").strip().lower() in ("y", "yes")


def set_up(*, yes: bool) -> Settings:
    if find_settings() is None:
        print("Setting up", flush=True)
        if call("init", *(["--yes"] if yes else [])) != 0 or find_settings() is None:
            raise PlaytesterError(
                "The game is not set up yet.", "playtester init --yes, then the same command"
            )
    return load_settings()


def priced(start: Start, model: str) -> list[str]:
    """We know what Claude models cost, so the price that was given is for the others."""
    return ["--price", start.price] if start.price and model.startswith("openai:") else []


def play(start: Start, most: float) -> None:
    length = start.length
    words = ["--taste", "--agent", start.agent, "--goal", start.goal_name or start.goal + go_on(length),
             "--reflect-every", str(length.reflect_every),
             "--max-actions", str(length.actions), "--max-minutes", f"{length.minutes:g}",
             "--max-cost", f"{most:.4f}", "--out", str(start.folder), "--yes",
             *priced(start, start.agent)]  # fmt: skip
    code = call("run", *words)
    if code not in (0, 1):  # 1 is a game that crashed, which is worth a judge's look too
        raise PlaytesterError("The playtest was broken off.", "Start again: playtester fun --new")
    state = {"length": length.name, "agent": start.agent, "goal": start.goal}
    (start.folder / STATE).write_text(json.dumps(state, ensure_ascii=False) + "\n", encoding="utf-8")


def then(name: str, start: Start, most: float, file: str, again: str) -> None:
    """A paid step behind the playing. A failure says that what came before is kept."""
    kept = f"What was done so far is kept, and is not paid for again. Go on with: {again}"
    folder = start.folder
    try:
        call(name, str(folder), "--model", start.judge, "--max-cost", f"{most:.4f}", "--yes",
             *priced(start, start.judge))  # fmt: skip
    except PlaytesterError as error:
        raise PlaytesterError(error.message, f"{error.fix} {kept}".strip()) from error
    if not (folder / file).is_file():
        raise PlaytesterError(f"`playtester {name}` wrote no {file}.", kept)


def improvements(folder: Path) -> list[str]:
    try:
        found = json.loads((folder / IMPROVEMENTS_FILE).read_text(encoding="utf-8"))["improvements"]
        return [f"  {number}. {one['title']}  ({one['effort']})" for number, one in enumerate(found, 1)]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise PlaytesterError(f"{folder / IMPROVEMENTS_FILE} cannot be read: {error}") from error


def say(number: int, text: str) -> None:
    print(f"\n[{number}/4] {text}", flush=True)


def command(args: argparse.Namespace) -> int:
    folder = Path(args.folder).expanduser()
    if not folder.is_dir():
        raise PlaytesterError(f"There is no folder {folder}.")
    with contextlib.chdir(folder):  # where each step looks for playtester.toml
        return _cycle(args)


def _cycle(args: argparse.Namespace) -> int:
    settings = set_up(yes=args.yes)
    start = begin(settings, args)
    if start.played:
        print(f"Going on with {start.folder.name}, which is played already. To play again: --new")
    else:
        say(1, "Trying the game")
        if call("doctor", str(settings.root)) != 0:
            raise PlaytesterError(
                "The game is not ready.", "Mend what is MISSING above, then the same command."
            )
    if not start.own_goal:
        print(f"\nplaytester.toml has no goal for `{start.length.name}` under [goals], so the player gets "
              "a general one. Better: read the game and write one that fits.")  # fmt: skip
    print(f"\nGoal: {start.goal}\n{offer(start)}", flush=True)
    if args.estimate:
        return 0
    if not agreed(yes=args.yes):
        print("Nothing was played, and nothing was spent.")
        return 1
    most = limits(start)
    again = " ".join(["playtester fun --yes", *_same(args)])
    if not start.played:
        say(2, f"{start.agent} plays and thinks aloud")
        play(start, most["run"])
    if not start.judged:
        say(3, "A judge reads every thought of the player")
        then("judge", start, most["judge"], TASTE_FILE, again)
    if start.improve:
        say(4, "A feedback agent looks for what to change in your code")
        then("improve", start, most["improve"], IMPROVEMENTS_FILE, again)
    _finish(start)
    return 0


def _same(args: argparse.Namespace) -> Sequence[str]:
    words = [] if args.folder == "." else [shlex.quote(args.folder)]
    words += [] if args.length == "short" else ["--length", args.length]
    words += ["--goal", shlex.quote(args.goal)] if args.goal else []
    words += [] if args.improve else ["--no-improve"]
    for flag in ("agent", "judge", "price", "max_cost"):
        value = getattr(args, flag)
        words += [f"--{flag.replace('_', '-')}", str(value)] if value is not None else []
    return words


def _finish(start: Start) -> None:
    from playtester.report.write import write_report

    report = write_report(start.folder)
    listed = improvements(start.folder) if start.improve else []
    done = max((player["actions"] for player in report.data["players"]), default=0)
    if done < start.length.actions / 4:
        print(f"\nThe player was done after {done} of {start.length.actions} actions. A larger goal for "
              f"`{start.length.name}` under [goals] in playtester.toml shows more of the game.")  # fmt: skip
    if start.improve:
        print("\nWhat to improve, most useful first:" if listed else "\nNo improvement was suggested.")
        print("\n".join(listed))
    print(f"\nReport:       {report.path / 'report.html'}")
    if start.improve:
        print(f"Improvements: {start.folder / IMPROVEMENTS_FILE}")
    print("What a model says about itself is not a measure of fun. Change the game, run this again with "
          "--new, and compare: playtester report OLD NEW")  # fmt: skip
