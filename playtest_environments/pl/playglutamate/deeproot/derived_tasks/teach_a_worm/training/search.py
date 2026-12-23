"""A plain search: the cross-entropy method, as an agent might write it. It made the README's table.

    python training/search.py --minutes 10 --workers 2 --seed 0 --out numbers.json

Try many worms, keep the best, look for more like them, and repeat. `--careful` begins with more worms, and
later lets each live more lives, because one life says little.
"""

import argparse
import json
import os
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from statistics import fmean, pstdev

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "task" / "shared"))

from crawl import NUMBERS, crawl

CHECKS = range(900_000, 900_300)  # lives that no search is steered by. Only the curve uses them


def life(job):
    return crawl(*job)


def score(pool, numbers, seeds=CHECKS):
    return fmean(pool.map(life, [(numbers, seed) for seed in seeds], chunksize=10))


def one_round(pool, luck, centre, spread, crowd=48, keep=10, lives=6):
    """The middle of the best worms of a crowd around `centre`. `spread` is changed in place."""
    worms = [centre, *([luck.gauss(m, s) for m, s in zip(centre, spread)] for _ in range(crowd - 1))]
    seeds = [luck.randrange(10**6, 10**12) for _ in range(lives)]
    ate = pool.map(life, [(worm, seed) for worm in worms for seed in seeds], chunksize=lives)
    order = sorted(range(crowd), key=lambda n: -sum(ate[n * lives : (n + 1) * lives]))[:keep]
    for k, column in enumerate(zip(*(worms[n] for n in order))):
        spread[k] = max(0.05, 0.3 * spread[k] + 0.7 * pstdev(column) + 0.02)
    return [0.3 * old + 0.7 * fmean(column) for old, column in zip(centre, zip(*(worms[n] for n in order)))]


def search(pool, minutes, luck, say, *, careful=False):
    centre, spread = [0.0] * NUMBERS, [1.0] * NUMBERS
    begin, told, round_, best = time.monotonic(), 0.0, 0, (0.0, centre)
    while (spent := (time.monotonic() - begin) / 60) < minutes:
        crowd, keep, lives = (
            (48, 10, 6) if not careful else (96, 16, 6) if spent < minutes / 3 else (96, 16, 16)
        )
        centre = one_round(pool, luck, centre, spread, crowd, keep, lives)
        round_ += 1
        # Looks come at 1, 2, 3, 5, 7, 10, 14... minutes, so that they cost little.
        if spent >= told:
            now = score(pool, centre)
            best = max(best, (now, centre))
            say(
                {
                    "minutes": round((time.monotonic() - begin) / 60, 1),
                    "round": round_,
                    "score": round(now, 3),
                }
            )
            told = max(spent + 0.9, spent * 1.35)
    now = score(pool, centre)
    say({"minutes": round((time.monotonic() - begin) / 60, 1), "round": round_, "score": round(now, 3)})
    return max(best, (now, centre))[1] if careful else centre


def see_it_crawl(file):
    """Printed when a search ends. A short path if there is one, from the folder where it was started."""
    page = Path(__file__).resolve().parents[1] / "watch" / "crawl_page.py"
    try:
        page = os.path.relpath(page)
    except ValueError:  # another drive of Windows
        pass
    print(f'See it crawl: uv run python "{page}" "{file}"')


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--careful", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with Pool(args.workers) as pool, args.out.with_suffix(".jsonl").open("w", encoding="utf-8") as log:

        def say(row):
            log.write(json.dumps(row) + "\n")
            log.flush()

        numbers = search(pool, args.minutes, random.Random(args.seed), say, careful=args.careful)
    args.out.write_text(json.dumps([round(n, 4) for n in numbers]) + "\n", encoding="utf-8")
    see_it_crawl(args.out)


if __name__ == "__main__":
    main()
