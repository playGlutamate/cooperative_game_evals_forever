"""Writes `task/solution/learner/worms.json`, what the solution knows before it meets anybody.

    uv run python <path to this file>      # two and a half minutes on one CPU core

It fights many worms with many tactics, keeps the tactics that together beat most worms, and notes for each of
200 other worms how often each of them wins and how long the fights take.
"""

from __future__ import annotations

import json
import random
import statistics
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(REPOSITORY), str(HERE.parents[1] / "environment"), str(HERE / "task/shared")]

from strange import Tactics, Worm, fight  # noqa: E402

CANDIDATES, KEPT = 140, 28
FIRST_WORMS, NOTED_WORMS = range(50_000, 50_040), range(51_000, 51_200)
FIGHTS = 8

type Note = list[float]  # share won, mean steps, their spread


def sensible(rng: random.Random) -> Tactics:
    """Strike in one phase, now and then in two, from close by, and stay away otherwise."""
    strikes = [0.0, 0.0, 0.0]
    strikes[rng.randrange(3)] = 1.0
    if rng.random() < 0.3:
        strikes[rng.randrange(3)] = 1.0
    circle, charge, rest = (float(rng.randint(0, 2) if s else rng.randint(1, 7)) for s in strikes)
    return Tactics(circle, charge, rest, *strikes)


def notes(job: tuple[int, list[Tactics]]) -> list[Note]:
    seed, tactics = job
    worm, found = Worm.random(random.Random(seed)), []
    for one in tactics:
        fights = [fight(worm, one, seed * 7919 + n) for n in range(FIGHTS)]
        steps = [f.steps for f in fights]
        share = sum(f.won for f in fights) / FIGHTS
        found.append([share, round(statistics.fmean(steps), 1), round(statistics.pstdev(steps), 1)])
    return found


def main() -> None:
    rng = random.Random(11)
    tried = sorted({sensible(rng) for _ in range(400)}, key=lambda t: tuple(t.to_json().values()))
    tried = rng.sample(tried, CANDIDATES)
    with Pool() as pool:
        first = pool.map(notes, [(seed, tried) for seed in FIRST_WORMS], chunksize=1)
        kept: list[int] = []
        best = [0.0] * len(first)
        for _ in range(KEPT):  # always the one that adds most to what the others can beat

            def total(i: int, best: list[float] = best) -> float:
                return sum(max(b, worm[i][0]) for b, worm in zip(best, first, strict=True))

            new = max((i for i in range(len(tried)) if i not in kept), key=total)
            kept.append(new)
            best = [max(b, worm[new][0]) for b, worm in zip(best, first, strict=True)]
        tactics = [tried[i] for i in kept]
        noted = pool.map(notes, [(seed, tactics) for seed in NOTED_WORMS], chunksize=1)
    data = {"tactics": [t.to_json() for t in tactics], "worms": noted}
    path = HERE / "task/solution/learner/worms.json"
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {path}; the kept tactics win {statistics.fmean(best):.2f} against the first worms")


if __name__ == "__main__":
    main()
