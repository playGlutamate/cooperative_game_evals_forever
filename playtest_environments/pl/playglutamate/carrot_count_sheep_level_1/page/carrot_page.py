"""The page that people play on. It adds to the game's own small server what is for people only.

It lies outside `environment/` because released tasks copy that folder into their containers. A change there
would change what an agent meets, and posted results would no longer match. This page can change at any time.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from functools import cache
from http import HTTPStatus
from pathlib import Path
from urllib.parse import urlsplit

from carrot_count_sheep.env import LEVEL_1, CarrotCountSheepEnv
from carrot_count_sheep.server import CONTENT_TYPES, DEFAULT_PORT, HOST, GameServer, Handler

from interfaces.rollout import Replay
from interfaces.serialization import JsonObject

PAGE = Path(__file__).resolve().parent

# Loaded by path: `level` is too common a name to put on the import path.
_spec = importlib.util.spec_from_file_location(
    "carrot_workshop", PAGE.parent / "community_levels" / "level.py"
)
workshop = sys.modules[_spec.name] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(workshop)

LEVEL_1_ID = "level_1"
# A board that takes longer than about a second to solve is shown without its shortest win.
MAX_POSITIONS = 50_000
SHORTEST_WIN = 21
ROLLOUTS = PAGE.parent / "derived_tasks" / "basic_play_test" / "rollouts"


def winning_try(replay: Replay) -> JsonObject:
    """Moves since the last restart, which is what the page counts for you, and how many tries it took."""
    names = [step.action.name for step in replay.steps]
    tries = names.count("restart") + 1
    moves = names[::-1].index("restart") if tries > 1 else len(names)
    return {"moves": moves, "tries": tries}


def comparison(rollouts: Path = ROLLOUTS) -> JsonObject:
    """Each model's best win, with every state to watch and its playtest note.

    A copy of the game without the posted attempts has none, and that is fine.
    """
    best: dict[str, JsonObject] = {}
    for file in sorted(rollouts.glob("*/*/rollout.json")):
        record = json.loads(file.read_text(encoding="utf-8"))
        replay_file = file.with_name("replay.json")
        if not record["verdict"]["passed"] or not replay_file.is_file():
            continue
        replay = Replay.from_json(json.loads(replay_file.read_text(encoding="utf-8")))
        entry = {
            "model": record["model"],
            **winning_try(replay),
            "note": "\n\n".join(record["final_messages"]),
            "states": [replay.initial_state, *(step.state for step in replay.steps)],
        }
        if entry["model"] not in best or entry["moves"] < best[entry["model"]]["moves"]:
            best[entry["model"]] = entry
    return {"shortest": SHORTEST_WIN, "models": sorted(best.values(), key=lambda entry: entry["moves"])}


def credits(level: Path) -> JsonObject:
    """The title and author that a level file names in its `; title=` and `; by=` lines."""
    found = {"title": "", "by": ""}
    for line in level.read_text(encoding="utf-8").splitlines():
        key, _, value = line.lstrip("; ").partition("=")
        if line.startswith(";") and key.strip() in found:
            found[key.strip()] = value.strip()
    return dict(found)


def shelf() -> dict[str, Path]:
    """Level 1 and every community level, by the name that the page asks for them with."""
    files = {
        file.relative_to(workshop.HERE).with_suffix("").as_posix(): file
        for file in workshop.community_levels()
    }
    return {LEVEL_1_ID: LEVEL_1, **files}


def shelf_json(playing: Path) -> list[JsonObject]:
    """What the page needs to show each level. A draft that is no level yet says what is wrong."""
    shown = []
    for name, file in shelf().items():
        try:
            if file != LEVEL_1:
                workshop.open_level(file)
            state = CarrotCountSheepEnv(file).view()
        except (ValueError, OSError) as error:
            shown.append({"id": name, "file": file.name, "error": f"Not a level yet: {error}"})
            continue
        words = credits(file) if file != LEVEL_1 else {"title": "Level 1", "by": "playGlutamate"}
        shown.append({"id": name, **words, "state": state, "playing": file == playing.resolve()})
    lost = {file: place for file, place in workshop.strays().items() if file not in set(shelf().values())}
    shown += [{"id": file.name, "file": file.name, "error": place} for file, place in lost.items()]
    return shown


@cache
def shortest_win(text: str) -> int | None:
    """None if the level cannot be won, or would take too long to solve."""
    try:
        return len(workshop.solve(workshop.parse_level(text), MAX_POSITIONS).path)
    except ValueError:
        return None


class PageHandler(Handler):
    server: PageServer

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        answers = {
            "/api/level": lambda: credits(self.server.level),
            "/api/attempts": self.server.attempts,
            "/api/levels": lambda: {"levels": shelf_json(self.server.level)},
        }
        if path not in answers:
            super().do_GET()
        elif self._is_local():
            self._send_json(answers[path]())

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/api/level":
            super().do_POST()
            return
        self.close_connection = True
        if not self._is_local():
            return
        try:
            # Looked up, never joined onto a path.
            file = shelf().get(str(self._read_json().get("id")))
            if file is None:
                raise ValueError("there is no such level")
            self.server.open(file)
        except (ValueError, OSError) as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))
            return
        self._send_json(credits(file))


class PageServer(GameServer):
    """Serves one level. `render.js` and the pictures are the game's own, everything else is from `web/`."""

    def __init__(self, port: int = DEFAULT_PORT, level: Path = LEVEL_1) -> None:
        env = CarrotCountSheepEnv(level)  # first, so that a bad level leaves no open port behind
        super().__init__(port)
        self.RequestHandlerClass = PageHandler
        self.env, self.level = env, level
        self.files |= {f"/{p.name}": p for p in (PAGE / "web").iterdir() if p.suffix in CONTENT_TYPES}
        self.files["/"] = self.files["/index.html"]

    def open(self, level: Path) -> None:
        env = CarrotCountSheepEnv(level)
        with self.lock:
            self.env, self.level = env, level

    def attempts(self) -> JsonObject:
        """Models have attempted level 1 only."""
        if self.level == LEVEL_1:
            return comparison()
        return {"shortest": shortest_win(self.level.read_text(encoding="utf-8")), "models": []}


def serve(port: int = DEFAULT_PORT) -> None:
    try:
        server = PageServer(port)
    except OSError as error:
        sys.exit(f"cannot use port {port}: {error.strerror}. Try another with --port.")
    with server:
        print(f"Carrot Count Sheep is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
