"""How often simple players keep enough people on one island. The table in the task's README comes from here.

uv run python playtest_environments/pl/playglutamate/neapholm/baselines/measure.py --seed 6
"""

from __future__ import annotations

import argparse
import random
from concurrent.futures import ProcessPoolExecutor
from statistics import mean, median

from keeper import HEXES, Job, make_island, order, play, random_style, refuse
from neapholm.engine import GOAL


def at_random(seed: int, luck: int) -> int:
    """Any job that is possible now, then any tile for it."""
    rng, island = random.Random(luck), make_island(seed)
    while not island.over:
        options = {
            job: tiles
            for job in Job
            if (tiles := [at for at in HEXES if not refuse(island, job, at)])
            and (job is not Job.SLEEP or island.idle == 0)
        }
        job = rng.choice(list(options))
        order(island, job, rng.choice(options[job]))
    return island.hands


def keeper(seed: int, luck: int) -> int:
    """`keeper.py` with a style drawn at random, played once."""
    rng, start = random.Random(luck), make_island(seed)
    return play(start, random_style(start, rng)).island.hands


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--seed", type=int, default=6)
    args = parser.parse_args()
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
