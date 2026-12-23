"""The page that people play on. It adds to the game's own small server what is for people only.

It lies outside `environment/` because released tasks copy that folder into their containers. A change there
would change what an agent meets, and posted results would no longer match. This page can change at any time.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

from carrot_count_sheep.env import LEVEL_1, CarrotCountSheepEnv
from carrot_count_sheep.server import CONTENT_TYPES, DEFAULT_PORT, HOST, GameServer, Handler

from interfaces.rollout import Replay
from interfaces.serialization import JsonObject

PAGE = Path(__file__).resolve().parent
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


class PageHandler(Handler):
    server: PageServer

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path not in ("/api/level", "/api/attempts"):
            super().do_GET()
        elif self._is_local():
            self._send_json(credits(self.server.level) if path == "/api/level" else self.server.attempts())


class PageServer(GameServer):
    """Serves one level. `render.js` and the pictures are the game's own, everything else is from `web/`."""

    def __init__(self, port: int = DEFAULT_PORT, level: Path = LEVEL_1) -> None:
        env = CarrotCountSheepEnv(level)  # first, so that a bad level leaves no open port behind
        super().__init__(port)
        self.RequestHandlerClass = PageHandler
        self.env, self.level = env, level
        self.files |= {f"/{p.name}": p for p in (PAGE / "web").iterdir() if p.suffix in CONTENT_TYPES}
        self.files["/"] = self.files["/index.html"]

    def attempts(self) -> JsonObject:
        """Nobody has attempted any other level."""
        return comparison() if self.level == LEVEL_1 else {"shortest": None, "models": []}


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
