"""Watch the reference bot play: `uv run python <path to this file> --seeds 1-8`."""

from __future__ import annotations

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(HERE), str(HERE.parent / "environment"), str(REPOSITORY)]

from deeproot.__main__ import write_film  # noqa: E402
from deeproot.engine import MAX_STEPS, Game  # noqa: E402
from deeproot.film import Recorder  # noqa: E402
from train_live import bot_for  # noqa: E402


def play(
    seed: int,
    limit: int = MAX_STEPS,
    checkpoint: Path | None = None,
    film: Path | None = None,
    actions: Path | None = None,
) -> str:
    numbers = json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint else None
    game, bot, start = Game(seed), bot_for(numbers), time.perf_counter()
    recorder = Recorder(game) if film else None
    taken, reached = [], []
    while game.status == "playing" and game.step_count < limit:
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
        taken.append(action)
        reached += [f"{e['name']}@{game.step_count}" for e in game.events if e["kind"] == "milestone"]
        if recorder:
            recorder.frame()
    if film and recorder:
        write_film(recorder, film)
    if actions:
        actions.write_text(json.dumps(taken, separators=(",", ":")) + "\n", encoding="utf-8")
    spent = time.perf_counter() - start
    return f"seed {seed}: {game.status} at step {game.step_count} in {spent:.1f}s  {' '.join(reached)}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="1-4", help="one seed, or a range such as 1-8")
    parser.add_argument("--steps", type=int, default=MAX_STEPS, help="stop here")
    parser.add_argument("--checkpoint", type=Path, help="play with these numbers, not the trained ones")
    parser.add_argument("--film", type=Path, help="one seed only: write its film")
    parser.add_argument("--actions", type=Path, help="one seed only: write its actions")
    args = parser.parse_args()
    first, _, last = args.seeds.partition("-")
    seeds = range(int(first), int(last or first) + 1)
    if len(seeds) == 1:
        print(play(seeds[0], args.steps, args.checkpoint, args.film, args.actions))
        return
    if args.film or args.actions:
        parser.error("--film and --actions need a single seed")
    with Pool() as pool:
        for line in pool.starmap(play, [(seed, args.steps, args.checkpoint) for seed in seeds]):
            print(line)


if __name__ == "__main__":
    main()
