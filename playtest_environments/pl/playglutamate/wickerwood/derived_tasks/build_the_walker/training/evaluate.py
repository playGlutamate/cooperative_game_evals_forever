"""Walk the reference bot through many woods, as the grader does. `uv run python <this file>`"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
from statistics import fmean, median

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
TASK = HERE.parent / "task"
sys.path[:0] = [
    str(p)
    for p in (
        HERE,
        TASK / "solution/bot",
        TASK / "shared",
        HERE.parents[2] / "environment",
        HERE.parents[2] / "baselines",
        REPOSITORY,
    )
]

from bot import PARAMS, Bot  # noqa: E402
from players import PLAYERS  # noqa: E402
from start import START  # noqa: E402
from watching import observe  # noqa: E402
from wickerwood.engine import FLOORS, Game, Option  # noqa: E402

# The same bot before and after training.
BOTS = {"untrained": START, "trained": PARAMS}
# From `baselines/`, for the comparison.
OTHERS = ("random", "greedy", "search")


def walk(job: tuple[str, int]) -> tuple[bool, int, float]:
    name, seed = job
    game = Game(seed)
    if name in OTHERS:
        rng = random.Random(seed)

        def act() -> Option:
            options = game.options()
            # As in `measure.py`: a player without a choice is not asked, which would use up its luck.
            return options[0] if len(options) == 1 else PLAYERS[name](game, rng)
    else:
        bot = Bot(BOTS[name])

        def act() -> Option:
            return game.options()[bot.act(json.loads(json.dumps(observe(game)))) - 1]

    began = time.monotonic()
    while game.options():
        game.pick(act())
    return game.phase == "won", game.floors_cleared, time.monotonic() - began


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="1001-1200", help="first-last")
    parser.add_argument("--json", type=Path, help="also write the counts to this file")
    parser.add_argument("--bots", nargs="+", default=list(BOTS), choices=[*OTHERS, *BOTS])
    args = parser.parse_args()
    first, last = map(int, args.seeds.split("-"))
    counts: dict[str, dict[str, float]] = {}
    with Pool() as pool:
        for name in args.bots:
            walks = pool.map(walk, [(name, seed) for seed in range(first, last + 1)], chunksize=1)
            floors = [floor for _, floor, _ in walks]
            seconds = [s for _, _, s in walks]
            print(
                f"{name:10} won {sum(won for won, _, _ in walks)} of {len(walks)}, "
                f"{fmean(floors):.1f} of {FLOORS} floors on average, "
                f"{median(seconds):.1f}s in the middle wood and {max(seconds):.1f}s in the longest",
                flush=True,
            )
            counts[name] = {
                "woods": len(walks),
                "wins": sum(won for won, _, _ in walks),
                "mean_floors": round(fmean(floors), 2),
            }
            print(
                "           floors cleared:walks ", *(f"{f}:{n}" for f, n in sorted(Counter(floors).items()))
            )
    if args.json:
        told = {"seeds": [first, last], "bots": counts}
        args.json.write_text(json.dumps(told, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
