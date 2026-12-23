"""The recorded runs of one world, played again to make films, for the pages that compare them."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

from film_page import read_film  # noqa: E402

SEED = 4242  # chosen before anybody had seen it played


def check_films(films: dict[str, bytes]) -> int:
    """All runs must be real and start in the very same world. Returns its seed."""
    worlds = set()
    for name, film in films.items():
        data = read_film(film)
        if data.get("synthetic"):
            raise ValueError(f"the {name} film is synthetic: only real runs belong here")
        worlds.add((data["seed"], json.dumps([data["size"], data["palette"], data["blocks"]])))
    if len(worlds) != 1:
        raise ValueError("the films must start in the same world")
    return next(iter(worlds))[0]


def play_again(run: str, folder: Path) -> bytes:
    """The film of a recorded run, made by playing its actions in the game once more."""
    game, film = WEB.parent, folder / f"{run}.json"
    actions = game / "films" / f"seed{SEED}_{run}.actions.json"
    command = [sys.executable, str(game / "play.py"), "replay", str(actions)]
    command += ["--seed", str(SEED), "--film", str(film)]
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
    return film.read_bytes()
