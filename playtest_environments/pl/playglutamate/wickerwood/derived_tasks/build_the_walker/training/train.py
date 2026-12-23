"""Train the reference walker's numbers by the cross-entropy method: `uv run python <this file> --rounds 30`.

Each round draws sets of numbers around the current ones, walks the same new woods with all of them, and
moves towards the best. To be quick, the bot trains with one imagined future and few lines for each turn.
Woods to train on have seeds from 1,000,000 on, and the 400 woods of the curve start at 900,000.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from statistics import fmean, pstdev

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
BOT = HERE.parent / "task" / "solution" / "bot"
sys.path[:0] = [str(HERE), str(BOT), str(HERE.parents[2] / "environment"), str(REPOSITORY)]
if not (BOT / "params.json").exists():
    (BOT / "params.json").write_text("{}")

from bot import best_turn, choose  # noqa: E402
from start import START  # noqa: E402
from wickerwood.engine import FLOORS, Game  # noqa: E402

FELLER_BARK, QUICK_BEAM = 165, 4
NAMES = sorted(START)
# Numbers near zero still need room to move.
SPREAD = {name: max(0.3 * abs(START[name]), 0.1) for name in NAMES}


def walk(job: tuple[dict[str, float], int]) -> float:
    """1 is a win, and less is how far it got."""
    numbers, seed = job
    game, rng, feller = Game(seed), random.Random(seed), FELLER_BARK
    # As it was when `curve.jsonl` was made: the map of this seed, with other luck.
    game = game.imagine(rng.getrandbits(63))
    while options := game.options():
        if len(options) == 1:
            game.pick(options[0])
        elif game.fight is not None:
            if game.fight.kind == "boss":
                feller = game.fight.foes[0].bark
            game.pick(best_turn(game.imagine(rng.getrandbits(63)), QUICK_BEAM, numbers)[1])
        else:
            game.pick(choose(game, options, numbers))
    if game.phase == "won":
        return 1.0
    # A walk that ends at the Feller is worth more, the nearer he was to falling.
    return 0.5 * game.floors_cleared / FLOORS + 0.3 * (1 - feller / FELLER_BARK)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=30)
    parser.add_argument("--sets", type=int, default=40)
    parser.add_argument("--best", type=int, default=10)
    parser.add_argument("--woods", type=int, default=120)
    parser.add_argument("--log", type=Path, default=HERE / "curve.jsonl")
    args = parser.parse_args()
    rng = random.Random(1)
    middle, spread = dict(START), dict(SPREAD)
    began = time.monotonic()
    args.log.write_text("", encoding="utf-8")
    with Pool() as pool:
        for number in range(args.rounds + 1):
            check = pool.map(walk, [(middle, 900_000 + n) for n in range(400)], chunksize=10)
            line = {
                "round": number,
                "seconds": round(time.monotonic() - began),
                "won_of_400": sum(s == 1.0 for s in check),
                "score": round(fmean(check), 4),
                "numbers": {n: round(middle[n], 3) for n in NAMES},
            }
            with args.log.open("a", encoding="utf-8") as log:
                log.write(json.dumps(line) + "\n")
            print(line["round"], line["seconds"], line["won_of_400"], line["score"], flush=True)
            if number == args.rounds:
                break
            sets = [{n: rng.gauss(middle[n], spread[n]) for n in NAMES} for _ in range(args.sets)]
            woods = [1_000_000 + number * args.woods + n for n in range(args.woods)]
            scores = pool.map(walk, [(s, w) for s in sets for w in woods], chunksize=20)
            means = [fmean(scores[i * args.woods : (i + 1) * args.woods]) for i in range(args.sets)]
            best = [sets[i] for i in sorted(range(args.sets), key=lambda i: -means[i])[: args.best]]
            for n in NAMES:
                values = [s[n] for s in best]
                middle[n] = 0.4 * middle[n] + 0.6 * fmean(values)
                spread[n] = 0.4 * spread[n] + 0.6 * max(pstdev(values), 0.15 * SPREAD[n])


if __name__ == "__main__":
    main()
