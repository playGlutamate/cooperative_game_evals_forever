"""The recorded runs behind the pictures: plays the bots once, then only their recorded actions.

uv run python recordings.py    # records the runs once more; only needed when RUNS changes
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
GAME = HERE.parents[2]
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
PLACES = [GAME / "environment", GAME / "reference_bot", GAME / "reference_bot" / "baselines", REPOSITORY]
sys.path[:0] = [str(p) for p in PLACES if str(p) not in sys.path]

# The bot and the world of each run, found by playing about 600 games. The bots are the repository's own.
RUNS = [
    ("first", 7079), ("zero", 7053), ("first", 7088), ("first", 7095),
    ("zero", 7059), ("first", 7055), ("first", 7056), ("first", 7197),
]  # fmt: skip
FOLDER = HERE / "recorded"


def record() -> None:
    from bot import Bot
    from deeproot.engine import Game
    from first_bot import Bot as FirstBot

    for number, (name, seed) in enumerate(RUNS, 1):
        game, actions = Game(seed), []
        bot = Bot({}) if name == "zero" else FirstBot()
        while game.status == "playing":
            action = bot.act(game.observe())
            game.step(action["name"], action.get("args"))
            actions.append({"name": action["name"], "args": action.get("args") or {}})
        run = {"bot": name, "seed": seed, "actions": actions}
        data = json.dumps(run, separators=(",", ":")).encode()
        (FOLDER / f"run_{number}.json.gz").write_bytes(gzip.compress(data, 9, mtime=0))


def film_of(number: int) -> dict[str, Any]:
    """The film of a run, played again from its actions."""
    from deeproot.__main__ import play

    run = json.loads(gzip.decompress((FOLDER / f"run_{number}.json.gz").read_bytes()))
    _, recorder = play(run["seed"], run["actions"])
    film: dict[str, Any] = recorder.film()
    return film


if __name__ == "__main__":
    record()
