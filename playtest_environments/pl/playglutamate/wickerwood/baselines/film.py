"""Record one run of a baseline as a film: `uv run python <this file> search 3013 walk.json.gz`."""

from __future__ import annotations

import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(HERE), str(HERE.parent / "environment"), str(REPOSITORY)]

from players import PLAYERS  # noqa: E402
from wickerwood.engine import Game  # noqa: E402
from wickerwood.walk import pack, played  # noqa: E402


def main() -> None:
    name, seed, target = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3])
    game, rng, picks = Game(seed), random.Random(seed), []
    while options := game.options():
        option = options[0] if len(options) == 1 else PLAYERS[name](game, rng)
        picks.append(options.index(option) + 1)
        game.pick(option)
    target.write_bytes(pack(played(seed, picks)))
    print(f"{name} on seed {seed}: {game.phase} after {len(picks)} picks, {target.stat().st_size} bytes")


if __name__ == "__main__":
    main()
