"""Compares five bots on the same worlds: `uv run python <path to this file> --seeds curve`.

A game ends when its bot has thought for 60 seconds, as in the task `build_the_bot`. Only the first try comes
near that, so its row can differ a little from machine to machine.

The test seeds are for the final number only. Do not choose anything by them.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "baselines")]

from bot import Bot, trained  # noqa: E402
from first_bot import Bot as FirstBot  # noqa: E402
from first_try import Bot as FirstTry  # noqa: E402
from hand_fight import HandFight  # noqa: E402
from train import CURVE_SEEDS, MAX_STEPS, TEST_SEEDS, Game  # noqa: E402

SECONDS = 60.0
BOTS = {
    "from zero": lambda: Bot({}),
    "first try of another author": FirstTry,
    "first bot, by hand": FirstBot,
    "today's bot, fight by hand": lambda: HandFight({}),
    "trained": lambda: Bot(trained()),
}


def play(job: tuple[str, int]) -> tuple[bool, int, int, str]:
    name, seed = job
    game, bot, end = Game(seed), BOTS[name](), ""
    left = SECONDS
    while game.status == "playing" and game.step_count < MAX_STEPS:
        seen, start = game.observe(), time.monotonic()
        action = bot.act(seen)
        left -= time.monotonic() - start
        if left <= 0:
            return False, len(game.milestones), game.step_count, "out of time"
        try:
            game.step(action["name"], action.get("args"))
        except ValueError:
            game.step("wait")
        end = next((str(e["by"]) for e in game.events if e["kind"] == "death"), end)
    return game.status == "won", len(game.milestones), game.step_count, end


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", choices=["curve", "test"], default="curve")
    parser.add_argument("--only", choices=list(BOTS), help="play this bot only, and keep the other rows")
    args = parser.parse_args()
    seeds = CURVE_SEEDS if args.seeds == "curve" else TEST_SEEDS
    path = HERE / "training" / "comparison.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    rows = old.get(args.seeds, {}).get("bots", {}) if args.only else {}
    with Pool() as pool:
        for name in [args.only] if args.only else BOTS:
            results = pool.map(play, [(name, seed) for seed in seeds], chunksize=2)
            wins = [steps for won, _, steps, _ in results if won]
            rows[name] = {
                "games": len(results),
                "wins": len(wins),
                "mean_milestones": round(statistics.fmean(r[1] for r in results), 3),
                "median_steps_of_wins": statistics.median(wins) if wins else None,
                "deaths": dict(Counter(r[3] for r in results if not r[0]).most_common()),
            }
            print(name, rows[name], flush=True)
    old[args.seeds] = {"seeds": [seeds[0], seeds[-1]], "bots": {n: rows[n] for n in BOTS if n in rows}}
    path.write_text(json.dumps(old, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
