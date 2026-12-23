"""Record the untrained and the trained bot on one wood, as films for the game's page.

The wood was fixed before anybody saw it played: seed 4242, as in Deeproot. Whatever comes out is kept.
"""

from __future__ import annotations

import json
from pathlib import Path

from evaluate import BOTS, Bot, observe
from wickerwood.engine import Game
from wickerwood.walk import pack, played

SEED = 4242
FILMS = Path(__file__).resolve().parents[3] / "environment" / "films"


def picks(name: str) -> list[int]:
    game, bot = Game(SEED), Bot(BOTS[name])
    made = []
    while options := game.options():
        made.append(bot.act(json.loads(json.dumps(observe(game)))))
        game.pick(options[made[-1] - 1])
    return made


def main() -> None:
    for name in BOTS:
        film = played(SEED, picks(name))
        (FILMS / f"seed{SEED}_{name}.json.gz").write_bytes(pack(film))
        end = film["views"][-1]
        print(f"{name}: {film['result']} on floor {end['floor']} after {len(film['picks'])} picks")


if __name__ == "__main__":
    main()
