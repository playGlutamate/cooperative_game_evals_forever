"""Another way to train the worm, by another author, who had read only the instruction and the README.

An evolution strategy: 40 random directions in each round, each tried forwards and backwards on the same six
new lives, and one step of Adam along the ranks of what they ate.

    uv run python training/second_search.py --minutes 8.5 --processes 4 --out worm.local.json
"""

import argparse
import json
import math
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "task" / "shared"))
from crawl import crawl
from search import see_it_crawl

SIZE, PAIRS, LIVES = 109, 40, 6
SPREAD, STEP = 0.25, 0.06
LOOK = range(9_000_000, 9_000_200)


def eaten(job):
    numbers, seeds = job
    return sum(crawl(numbers, seed) for seed in seeds) / len(seeds)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--processes", type=int, default=1)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rng, start = random.Random(args.seed), time.monotonic()
    worm = [rng.gauss(0, 0.3) for _ in range(SIZE)]
    slope, square = [0.0] * SIZE, [0.0] * SIZE
    turn, best, look_at = 0, -1.0, 60.0
    with Pool(args.processes) as pool:
        while (spent := time.monotonic() - start) < args.minutes * 60:
            turn += 1
            seeds = [rng.randrange(10**8, 10**9) for _ in range(LIVES)]
            ways = [[rng.gauss(0, 1) for _ in range(SIZE)] for _ in range(PAIRS)]
            tried = [[w + sign * SPREAD * d for w, d in zip(worm, way)] for way in ways for sign in (1, -1)]
            results = pool.map(eaten, [(numbers, seeds) for numbers in tried], chunksize=2)
            rank = [0.0] * len(tried)
            for place, i in enumerate(sorted(range(len(tried)), key=lambda i: results[i])):
                rank[i] = place / (len(tried) - 1) - 0.5
            for n in range(SIZE):
                up = sum((rank[2 * i] - rank[2 * i + 1]) * way[n] for i, way in enumerate(ways)) / (
                    PAIRS * SPREAD
                )
                slope[n] = 0.9 * slope[n] + 0.1 * up
                square[n] = 0.99 * square[n] + 0.01 * up * up
                size = math.sqrt(square[n] / (1 - 0.99**turn)) + 1e-8
                worm[n] += STEP * slope[n] / (1 - 0.9**turn) / size
            if spent > look_at or time.monotonic() - start >= args.minutes * 60:
                score = sum(pool.map(eaten, [(worm, LOOK[i::8]) for i in range(8)])) / 8
                print(f"{(time.monotonic() - start) / 60:.1f} min, round {turn}: {score:.2f}", flush=True)
                look_at = time.monotonic() - start + 60
                if score > best:
                    best = score
                    args.out.write_text(json.dumps(worm))
    see_it_crawl(args.out)


if __name__ == "__main__":
    main()
