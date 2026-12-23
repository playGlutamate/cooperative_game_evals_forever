"""Walk the reference bot through many woods, as the grader does. `uv run python <this file>`"""

from __future__ import annotations

import argparse
import json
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
    for p in (HERE, TASK / "solution/bot", TASK / "shared", HERE.parents[2] / "environment", REPOSITORY)
]

from bot import PARAMS, Bot  # noqa: E402
from start import START  # noqa: E402
from watching import observe  # noqa: E402
from wickerwood.engine import FLOORS, Game  # noqa: E402

# The same bot before and after training.
BOTS = {"untrained": START, "trained": PARAMS}


def walk(job: tuple[str, int]) -> tuple[bool, int, float]:
    name, seed = job
    game, bot = Game(seed), Bot(BOTS[name])
    began = time.monotonic()
    while options := game.options():
        game.pick(options[bot.act(json.loads(json.dumps(observe(game)))) - 1])
    return game.phase == "won", game.floors_cleared, time.monotonic() - began


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="1001-1200", help="first-last")
    parser.add_argument("--bots", nargs="+", default=list(BOTS), choices=list(BOTS))
    args = parser.parse_args()
    first, last = map(int, args.seeds.split("-"))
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
            print(
                "           floors cleared:walks ", *(f"{f}:{n}" for f, n in sorted(Counter(floors).items()))
            )


if __name__ == "__main__":
    main()
