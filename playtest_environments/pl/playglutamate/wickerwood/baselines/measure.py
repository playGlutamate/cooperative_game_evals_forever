"""Play many seeds with every baseline and print the counts: `uv run python <this file> --seeds 1-100`."""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(HERE), str(HERE.parent / "environment"), str(REPOSITORY)]

from players import PLAYERS  # noqa: E402
from wickerwood.engine import FLOORS, Game  # noqa: E402


def play(job: tuple[str, int]) -> dict[str, object]:
    name, seed = job
    game, rng = Game(seed), random.Random(seed)
    began = time.perf_counter()
    while options := game.options():
        if len(options) == 1:
            game.pick(options[0])
        else:
            game.pick(PLAYERS[name](game, rng))
    seconds = time.perf_counter() - began
    return {
        "player": name,
        "seed": seed,
        "won": game.phase == "won",
        "floors": game.floors_cleared,
        "picks": game.picks,
        "bark": game.bark,
        "seconds": round(seconds, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="1-100", help="first-last")
    parser.add_argument("--players", nargs="+", default=list(PLAYERS), choices=list(PLAYERS))
    parser.add_argument("--json", type=Path, help="also write every run to this file")
    args = parser.parse_args()
    first, last = map(int, args.seeds.split("-"))
    jobs = [(name, seed) for name in args.players for seed in range(first, last + 1)]
    with Pool() as pool:
        runs = pool.map(play, jobs, chunksize=2)
    print(f"seeds {first} to {last}, {FLOORS} floors")
    for name in args.players:
        mine = [r for r in runs if r["player"] == name]
        floors = [int(str(r["floors"])) for r in mine]
        picks = [int(str(r["picks"])) for r in mine]
        won = sum(bool(r["won"]) for r in mine)
        spread = " ".join(f"{floor}:{count}" for floor, count in sorted(Counter(floors).items()))
        print(f"{name:12} won {won} of {len(mine)}, floors cleared {mean(floors):.1f} on average, ", end="")
        long = [int(str(r["picks"])) for r in mine if r["won"]]
        seconds = sum(float(str(r["seconds"])) for r in mine)
        wins = f" ({median(long):.0f} in wins)" if long else ""
        print(f"{median(picks):.0f} picks in the middle run{wins}, {seconds:.0f}s")
        print(f"             floors cleared:runs  {spread}")
    if args.json:
        args.json.write_text("".join(json.dumps(r) + "\n" for r in runs), encoding="utf-8")


if __name__ == "__main__":
    main()
