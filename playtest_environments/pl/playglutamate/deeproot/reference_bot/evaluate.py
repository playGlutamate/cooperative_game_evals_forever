"""Compares four bots on the same worlds: `uv run python <path to this file> --seeds curve`.

The test seeds are for the final number only. Do not choose anything by them.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "baselines")]

from bot import Bot, trained  # noqa: E402
from first_bot import Bot as FirstBot  # noqa: E402
from hand_fight import HandFight  # noqa: E402
from train import CURVE_SEEDS, MAX_STEPS, TEST_SEEDS, Game  # noqa: E402

BOTS = {
    "from zero": lambda: Bot({}),
    "first bot, by hand": FirstBot,
    "today's bot, fight by hand": lambda: HandFight({}),
    "trained": lambda: Bot(trained()),
}


def play(job: tuple[str, int]) -> tuple[bool, int, int, str]:
    name, seed = job
    game, bot, end = Game(seed), BOTS[name](), ""
    while game.status == "playing" and game.step_count < MAX_STEPS:
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
        end = next((str(e["by"]) for e in game.events if e["kind"] == "death"), end)
    return game.status == "won", len(game.milestones), game.step_count, end


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", choices=["curve", "test"], default="curve")
    args = parser.parse_args()
    seeds = CURVE_SEEDS if args.seeds == "curve" else TEST_SEEDS
    rows = {}
    with Pool() as pool:
        for name in BOTS:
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
    path = HERE / "training" / "comparison.json"
    path.parent.mkdir(exist_ok=True)
    old = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    old[args.seeds] = {"seeds": [seeds[0], seeds[-1]], "bots": rows}
    path.write_text(json.dumps(old, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
