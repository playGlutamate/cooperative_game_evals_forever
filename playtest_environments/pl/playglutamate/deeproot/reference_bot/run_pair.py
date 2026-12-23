"""Watch two bots in one world: `python <path to this file> agreeing --seed 4242 --actions out.json`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from train_pair import MAX_STEPS, STRATEGIES, Game, pair


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("strategy", choices=list(STRATEGIES))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--actions", type=Path, help="write what both did, for `play.py replay`")
    args = parser.parse_args()
    game, bots, taken = Game(args.seed, 2), pair(args.strategy), []
    while game.status == "playing" and game.step_count < MAX_STEPS:
        taken.append([bot.act(game.observe(number)) for number, bot in enumerate(bots)])
        for number, action in enumerate(taken[-1]):
            game.step(action["name"], action.get("args"), number)
    if args.actions:
        args.actions.write_text(json.dumps(taken, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"seed {args.seed}: {game.status} at step {game.step_count}, {' '.join(game.milestones)}")


if __name__ == "__main__":
    main()
