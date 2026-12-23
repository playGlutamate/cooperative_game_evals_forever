"""How well simple players do, on one island or as planners on many. The tasks' READMEs quote it.

uv run python playtest_environments/pl/playglutamate/neapholm/baselines/measure.py --seed 6
uv run python playtest_environments/pl/playglutamate/neapholm/baselines/measure.py --planners
"""

from __future__ import annotations

import argparse
import random
import time
from concurrent.futures import ProcessPoolExecutor
from statistics import mean, median

from keeper import HEXES, Job, learn, make_island, order, play, random_style, refuse, score, vary
from neapholm.engine import GOAL


def at_random(seed: int, luck: int) -> int:
    """Any job that is possible now, then any tile for it."""
    rng, island = random.Random(luck), make_island(seed)
    while not island.over:
        if island.offer:
            learn(island, rng.choice(island.offer))
        options = {
            job: tiles
            for job in Job
            if (tiles := [at for at in HEXES if not refuse(island, job, at)])
            and (job is not Job.SLEEP or island.idle == 0)
            and job is not Job.LEARN
        }
        job = rng.choice(list(options))
        order(island, job, rng.choice(options[job]))
    return island.hands


def keeper(seed: int, luck: int) -> int:
    """`keeper.py` with a style drawn at random, played once."""
    rng, start = random.Random(luck), make_island(seed)
    return play(start, random_style(start, rng)).island.hands


PLANNED = range(1000, 1048)
SEARCHES = (0.0, 0.5, 2.0, 7.0)


def planner(seed: int) -> list[int]:
    """People kept by a search for a good style, after each of SEARCHES in seconds. 0 is the first style."""
    rng, start, began = random.Random(1), make_island(seed), time.monotonic()
    style = random_style(start, rng)
    best, kept = play(start, style), []
    for seconds in SEARCHES:
        while time.monotonic() - began < seconds:
            trial = random_style(start, rng) if rng.random() < 0.5 else vary(style, rng)
            found = play(start, trial)
            if score(found) > score(best):
                best, style = found, trial
        kept.append(best.island.hands)
    return kept


def compare_planners() -> None:
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(planner, PLANNED))
        guesses = list(pool.map(at_random, PLANNED, PLANNED))
    print(f"islands {PLANNED.start} to {PLANNED.stop - 1}, people on average")
    print(f"at random: {mean(guesses):.1f}")
    for seconds, people in zip(SEARCHES, zip(*rows, strict=True), strict=True):
        print(f"keeper, {seconds:g} s of search: {mean(people):.1f}, from {min(people)} to {max(people)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--seed", type=int, default=6)
    parser.add_argument("--planners", action="store_true", help="compare planners on 48 islands")
    args = parser.parse_args()
    if args.planners:
        compare_planners()
        return
    with ProcessPoolExecutor() as pool:
        for player, games in ((at_random, 200), (keeper, 600)):
            people = list(pool.map(player, [args.seed] * games, range(games), chunksize=20))
            won = sum(n >= GOAL for n in people)
            print(
                f"{player.__name__}: won {won} of {games}, people at the end: "
                f"average {mean(people):.1f}, middle {median(people):g}, most {max(people)}"
            )


if __name__ == "__main__":
    main()
