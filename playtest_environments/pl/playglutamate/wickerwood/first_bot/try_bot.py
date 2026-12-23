"""Try a Wickerwood bot of your own: read one walk with `--seed 1`, or measure it on many with `--seeds 1-50`.

docs/first-bot.md leads through it. The bot is a Python file with a class `Bot`, whose `act(seen)` returns the
number of an option, exactly as in the task `build_the_walker`.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from statistics import fmean, stdev
from typing import Any

HERE = Path(__file__).resolve().parent
GAME = HERE.parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
SHARED = GAME / "derived_tasks/build_the_walker/task/shared"
sys.path[:0] = [str(p) for p in (GAME / "baselines", GAME / "environment", SHARED, REPOSITORY)]

from players import PLAYERS  # noqa: E402
from watching import observe  # noqa: E402
from wickerwood.cards import CARDS, SEASONS  # noqa: E402
from wickerwood.engine import FLOORS, Fight, Game  # noqa: E402

type Chooser = Callable[[Game], object]
SHOWN_TURNS = 3


@dataclass(slots=True)
class Walk:
    game: Game
    ended_in: str = ""
    refused: int = 0
    floors: list[str] = field(default_factory=list)
    turns: list[str] = field(default_factory=list)


def load(name: str) -> Callable[[int], Chooser]:
    """A bot from a file, or one of the players in `baselines/`. A new one is made for every wood."""
    if name in PLAYERS:

        def begin(seed: int) -> Chooser:
            rng = random.Random(seed)

            def choose(game: Game) -> int:
                options = game.options()
                # As in `measure.py`: a player without a choice is not asked, which would use up its luck.
                return 1 if len(options) == 1 else options.index(PLAYERS[name](game, rng)) + 1

            return choose

        return begin
    spec = importlib.util.spec_from_file_location("my_bot", name)
    if spec is None or spec.loader is None or not Path(name).is_file():
        sys.exit(f"error: there is no bot called {name}. Give a Python file, or one of: {', '.join(PLAYERS)}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def start(seed: int) -> Chooser:
        bot = module.Bot()
        # Through JSON, as in the task, so that a bot that works here works there.
        return lambda game: bot.act(json.loads(json.dumps(observe(game))))

    return start


def blows(game: Game, fight: Fight) -> int:
    """What the foes are about to do to the walker, before guard."""
    return sum(
        game.blow(foe, e[1]) * (e[2] if len(e) == 3 else 1)
        for foe in fight.foes
        if foe.bark > 0
        for e in foe.move()
        if e[0] == "hit"
    )


def names(cards: list[str]) -> str:
    return ", ".join(CARDS[key].name for key in cards) or "nothing"


def walk(seed: int, choose: Chooser) -> Walk:
    walked = Walk(Game(seed))
    game, played, before = walked.game, [], 0
    while options := game.options():
        answer = choose(game)
        if type(answer) is not int or not 1 <= answer <= len(options):
            walked.refused += 1
            answer = len(options)
        option, fight = options[answer - 1], game.fight
        kind = ""
        if option[0] == "go":
            before = game.bark
        elif option[0] == "play" and fight is not None:
            played.append(fight.hand[int(option[1])])
        elif option[0] == "end" and fight is not None:
            line = f"  turn {fight.turn}, {SEASONS[fight.season]}: bark {game.bark}, played {names(played)}; "
            line += (
                f"left in hand {names(fight.hand)}; guard {fight.guard} against blows of {blows(game, fight)}"
            )
            walked.turns.append(line)
            played = []
        if fight is not None:
            kind = fight.kind
        game.pick(option)
        if game.fight is None and fight is not None:
            played = []
            walked.floors.append(f"  floor {game.floor}, {kind}: bark {before} -> {game.bark}")
            if game.phase == "lost":
                walked.ended_in = kind
            else:
                walked.turns.clear()
    return walked


def tell(seed: int, choose: Chooser) -> None:
    walked = walk(seed, choose)
    won = walked.game.phase == "won"
    print(f"Wood {seed}. Every fight, and the bark before and after it:")
    print("\n".join(walked.floors))
    if not won:
        print(f"The last turns of the fight that was lost ({walked.ended_in}):")
        print("\n".join(walked.turns[-SHOWN_TURNS:]))
    print(f"{'Won' if won else 'Lost'}: {walked.game.floors_cleared} of {FLOORS} floors cleared")
    if walked.refused:
        print(f"{walked.refused} answers were not on the list, and became the last option")


def give_or_take(values: list[float]) -> float:
    """Two standard errors: with other woods, the average would nearly always stay this close."""
    return 2 * stdev(values) / len(values) ** 0.5


def measure(name: str, seeds: range) -> list[float]:
    start = load(name)
    walks = [walk(seed, start(seed)) for seed in seeds]
    floors = [float(w.game.floors_cleared) for w in walks]
    won = sum(w.game.phase == "won" for w in walks)
    print(
        f"{name}: {fmean(floors):.1f} of {FLOORS} floors on average, "
        f"give or take {give_or_take(floors):.1f}. Won {won} of {len(walks)} woods"
    )
    ends = Counter(w.ended_in for w in walks if w.ended_in)
    if ends:
        print("  lost in: " + ", ".join(f"{kind} {count}" for kind, count in ends.most_common()))
    if refused := sum(w.refused for w in walks):
        print(f"  {refused} answers were not on the list, and became the last option")
    return floors


def compare(name: str, other: str, mine: list[float], theirs: list[float]) -> None:
    """Both walked the same woods, so the luck of the wood is taken out by comparing wood by wood."""
    apart = [a - b for a, b in zip(mine, theirs, strict=True)]
    middle, spread = fmean(apart), give_or_take(apart)
    print(
        f"{name} clears {abs(middle):.1f} floors {'more' if middle >= 0 else 'less'} than {other}, ", end=""
    )
    print(f"give or take {spread:.1f}: ", end="")
    if abs(middle) > spread:
        print("a real difference")
    else:
        print("too close to tell. Try more woods")


def woods(text: str) -> range:
    first, _, last = text.partition("-")
    if not (first.isdigit() and last.isdigit() and int(last) > int(first)):
        raise argparse.ArgumentTypeError("write the first and the last wood, such as 1-50")
    return range(int(first), int(last) + 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bot", help="your Python file, or a player from baselines/, such as greedy")
    how: Any = parser.add_mutually_exclusive_group(required=True)
    how.add_argument("--seed", type=int, help="walk through this one wood and tell what happened")
    how.add_argument("--seeds", type=woods, help="measure on all of these woods, such as 1-50")
    parser.add_argument("--against", help="with --seeds: another bot or player, on the same woods")
    args = parser.parse_args()
    if args.seed is not None:
        tell(args.seed, load(args.bot)(args.seed))
        return
    mine = measure(args.bot, args.seeds)
    if args.against:
        compare(args.bot, args.against, mine, measure(args.against, args.seeds))


if __name__ == "__main__":
    main()
