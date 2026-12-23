"""Games that show a run in their own player, such as Deeproot in 3D.

Such a game says how in its `environment.toml`:

    [film]
    schema = "deeproot-film/1"           # the `schema` in its film files
    player = "web/film_page.py"          # build_page(film: bytes, note: str) returns one whole page
    first = "films/first_win.json"       # what `replay <game>` opens
    from_replay = "my_game/walk.py"      # optional: film_of(replay: dict) -> bytes, from a replay.json
    note = "Who played it, and how."     # shown with that film
    learn = "web/learn_page.py"          # optional: recorded_page() returns the page for `--learn`
"""

from __future__ import annotations

import gzip
import json
import runpy
import tomllib
from dataclasses import dataclass
from pathlib import Path

from core import tasks
from core.probes import load_environment
from core.rollouts import environment_directory
from interfaces import Replay


@dataclass(frozen=True, slots=True)
class Player:
    game: str
    schema: str
    script: Path
    first: Path
    note: str
    from_replay: Path | None = None
    learn: Path | None = None

    def page(self, film: Path) -> str:
        note = self.note if film.resolve() == self.first.resolve() else ""
        return self.build(film.read_bytes(), note)

    def build(self, film: bytes, note: str) -> str:
        return str(runpy.run_path(str(self.script))["build_page"](film, note))

    def learn_page(self) -> str:
        """How the game's bot learned, from recorded runs. Only for games that name `learn`."""
        if self.learn is None:
            raise ValueError(f"{self.game} has no page about learning")
        return str(runpy.run_path(str(self.learn))["recorded_page"]())

    def replay_page(self, replay: Replay, note: str) -> str:
        """The page of a run that a grader recorded. Only for games that name `from_replay`."""
        if self.from_replay is None:
            raise ValueError(f"{self.game} makes no films from replays")
        # The script imports the game that it belongs to.
        load_environment(environment_directory(replay.environment))
        return self.build(runpy.run_path(str(self.from_replay))["film_of"](replay.to_json()), note)


def players() -> dict[str, Player]:
    """Every game that has a player of its own, by folder name."""
    found: dict[str, Player] = {}
    for file in sorted(tasks.ENVIRONMENTS.glob("*/*/*/environment/environment.toml")):
        film = tomllib.loads(file.read_text(encoding="utf-8")).get("film")
        if film:
            name, home = file.parent.parent.name, file.parent
            first = home / str(film["first"])
            maker = home / str(film["from_replay"]) if "from_replay" in film else None
            learn = home / str(film["learn"]) if "learn" in film else None
            found[name] = Player(
                name, str(film["schema"]), home / str(film["player"]), first, str(film["note"]), maker, learn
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
