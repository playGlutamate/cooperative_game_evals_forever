"""Games that show a run in their own player, such as Deeproot in 3D.

Such a game says how in its `environment.toml`:

    [film]
    schema = "deeproot-film/1"           # the `schema` in its film files
    player = "web/film_page.py"          # build_page(film: bytes, note: str) returns one whole page
    first = "films/first_win.json"       # what `replay <game>` opens
    note = "Who played it, and how."     # shown with that film
"""

from __future__ import annotations

import gzip
import json
import runpy
import tomllib
from dataclasses import dataclass
from pathlib import Path

from core import tasks


@dataclass(frozen=True, slots=True)
class Player:
    game: str
    schema: str
    script: Path
    first: Path
    note: str

    def page(self, film: Path) -> str:
        note = self.note if film.resolve() == self.first.resolve() else ""
        return str(runpy.run_path(str(self.script))["build_page"](film.read_bytes(), note))


def players() -> dict[str, Player]:
    """Every game that has a player of its own, by folder name."""
    found: dict[str, Player] = {}
    for file in sorted(tasks.ENVIRONMENTS.glob("*/*/*/environment/environment.toml")):
        film = tomllib.loads(file.read_text(encoding="utf-8")).get("film")
        if film:
            name, home = file.parent.parent.name, file.parent
            first = home / str(film["first"])
            found[name] = Player(
                name, str(film["schema"]), home / str(film["player"]), first, str(film["note"])
            )
    return found


def player_for(file: Path) -> Player | None:
    """The player of a film file, judged by its schema. None for anything else, such as a replay.json."""
    data = file.read_bytes()
    try:
        content = json.loads(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)
    except (ValueError, OSError, EOFError):
        return None
    schema = content.get("schema") if isinstance(content, dict) else None
    return next((p for p in players().values() if p.schema == schema), None)
