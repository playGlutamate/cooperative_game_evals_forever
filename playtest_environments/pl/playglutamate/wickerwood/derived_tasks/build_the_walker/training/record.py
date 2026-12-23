"""Record the untrained and the trained bot in two woods, as films for the game's page.

Both woods were fixed before anybody saw them played: seed 4242, as in Deeproot, and then 4243. Whatever comes
out is kept, and no third one was tried.
"""

from __future__ import annotations

import json
from pathlib import Path

from evaluate import BOTS, Bot, observe
from wickerwood.engine import Game
from wickerwood.walk import pack, played

SEEDS = (4242, 4243)
FILMS = Path(__file__).resolve().parents[3] / "environment" / "films"


def picks(name: str, seed: int) -> list[int]:
    game, bot = Game(seed), Bot(BOTS[name])
    made = []
    while options := game.options():
        made.append(bot.act(json.loads(json.dumps(observe(game)))))
        game.pick(options[made[-1] - 1])
    return made


def main() -> None:
    for seed in SEEDS:
        for name in BOTS:
            film = played(seed, picks(name, seed))
            (FILMS / f"seed{seed}_{name}.json.gz").write_bytes(pack(film))
            end = film["views"][-1]
            print(f"{seed} {name}: {film['result']} on floor {end['floor']} after {len(film['picks'])} picks")


if __name__ == "__main__":
    main()
