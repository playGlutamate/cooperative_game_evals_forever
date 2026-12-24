"""Play Deeproot in the browser, or watch a bot play it live.

Python owns the rules; the page draws frames and sends actions.

    python3 live.py --seed 3
    python3 live.py --seed 3 --bot ../../reference_bot/bot.py    # watch a bot
    python3 live.py --seed 3 --together                         # play with our bot beside you

A bot is a Python file with a class `Bot` whose `act(observation)` returns `{"name": ..., "args": {...}}`.
It runs as ordinary code on this machine, so only open bots you trust.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import sys
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from typing import Any, Protocol
from urllib.parse import urlsplit

WEB = Path(__file__).resolve().parent
REPOSITORY = next(p for p in WEB.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(p) for p in (WEB, WEB.parent, REPOSITORY) if str(p) not in sys.path]

from deeproot.blocks import ARMOUR, BLOCKS, FOOD, ID, LAYER, PLACEABLE, RECIPES, ROW, SZ  # noqa: E402
from deeproot.engine import BOSS_PHASES, KINDS, MAX_STEPS, REACH, STRIKE, Game  # noqa: E402
from deeproot.film import Recorder  # noqa: E402
from film_page import build_live_page, build_page  # noqa: E402

HOST = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_BODY = 4096
BOT_STEPS = 40  # the most steps in one request, of a bot or of somebody who waits
NEWS = {"dusk", "dawn", "milestone", "boss", "death"}  # what ends the waiting, as a blow does
SEEDS = 1_000_000
PARTNERS = WEB.parents[1] / "reference_bot"  # `partner.py` there plays beside a person


class Player(Protocol):
    def act(self, observation: dict[str, Any]) -> dict[str, Any]: ...


def load_bot(path: Path) -> type[Player]:
    """The class `Bot` of a file. Its folder is importable, for bots made of several files."""
    spec = importlib.util.spec_from_file_location("live_bot", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"{path} is not a Python file")
    sys.path.insert(0, str(path.resolve().parent))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    bot: type[Player] = module.Bot
    return bot


def load_partner() -> Any:
    """The bot that plays beside a person. It is loaded only when somebody asks for it."""
    if str(PARTNERS) not in sys.path:
        sys.path.append(str(PARTNERS))
    return importlib.import_module("partner").Partner()


class Session:
    """One game, and the film of it so far."""

    def __init__(
        self, seed: int, bot: type[Player] | None = None, bot_name: str = "", *, together: bool = False
    ) -> None:
        self.bot_class, self.bot_name = bot, bot_name
        self.can_pair = bot is None and (PARTNERS / "partner.py").is_file()
        self.restart(seed, together=together)

    def restart(self, seed: int, *, together: bool = False) -> None:
        if together and not self.can_pair:
            raise ValueError("there is no bot here that could play beside you")
        self.partner = load_partner() if together else None
        self.game = self.new_game(seed, 2 if together else 1)
        self.message = ""
        self.recorder = Recorder(self.game)
        self.bot = self.bot_class() if self.bot_class else None

    # A game by other rules, such as that of a strange island, has its own of these two.
    def new_game(self, seed: int, players: int) -> Game:
        return Game(seed, players)

    def page(self) -> str:
        return build_live_page()

    def step(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        done = self.game.step(name, args)
        self.message = self.game.message
        if self.partner:
            action = self.partner.act(self.game.observe(1))
            self.game.step(action["name"], action.get("args"), 1)
        self.recorder.frame()
        return self.recorder.film()["frames"][-1] | {"mining": self._mining(), "done": done}

    def wait(self, steps: int) -> list[dict[str, Any]]:
        """Lets time pass, and stops at the step in which something happens, or the bot beside you speaks."""
        frames: list[dict[str, Any]] = []
        health = self.game.players[0].health
        while self.game.status == "playing" and len(frames) < steps:
            frames.append(self.step("wait", {}))
            happened = {event["kind"] for event in frames[-1].get("events", ())}
            called = self.partner is not None and "said" in frames[-1]["players"][1]
            if self.game.players[0].health < health or happened & NEWS or called:
                break
        return frames

    def play_bot(self, steps: int) -> list[dict[str, Any]]:
        frames = []
        while self.bot and self.game.status == "playing" and len(frames) < steps:
            action = self.bot.act(self.game.observe())
            frames.append(self.step(str(action["name"]), action.get("args") or {}))
        return frames

    def _mining(self) -> dict[str, Any] | None:
        """The block being worked on, and how far it is, for the cracks."""
        p = self.game.players[0]
        if p.target < 0:
            return None
        hardness = BLOCKS[self.game.blocks[p.target]].hardness
        cell = [p.target % ROW, p.target // LAYER, p.target // ROW % SZ]
        return {"cell": cell, "done": p.progress / max(1, hardness)}

    def recipes(self) -> list[dict[str, Any]]:
        p, listed = self.game.players[0], []
        for item, recipe in RECIPES.items():
            enough = all(p.inventory.get(name, 0) >= n for name, n in recipe.needs)
            near = not recipe.station or self.game._near(p, ID[recipe.station])
            listed.append(
                {
                    "item": item,
                    "needs": [[name, n, p.inventory.get(name, 0)] for name, n in recipe.needs],
                    "station": recipe.station,
                    "near": near,
                    "ready": enough and near and item not in p.worn,
                    "worn": item in p.worn,
                }
            )
        return listed

    def news(self) -> dict[str, Any]:
        """What the page needs besides the frames."""
        return {
            "message": self.message,
            "status": self.game.status,
            **({"partner": self._partner()} if self.partner else {}),
            "steps_left": MAX_STEPS - self.game.step_count,
            "recipes": self.recipes(),
        }

    def _partner(self) -> dict[str, Any]:
        """What it is doing, in words, and which words of yours make sense to it now."""
        reached, galls = self.game.milestones, self.game.galls_left
        phase = "way"
        if "boss_down" in reached:
            phase = "home"
        elif not galls:
            phase = "fight"
        elif galls == 1:
            phase = "lair"
        shelter = self.partner.shelter
        night = {"phase": shelter.phase, "way": [[c & 63, c >> 12, c >> 6 & 63] for c in shelter.stair()]}
        you, bot = self.game.players
        armed = len(bot.worn) == len(ARMOUR) and {"iron_sword", "iron_pick"} <= set(bot.inventory)
        found = {"ready": armed, "calls": bot.said == "now", "slipped": you.slipped}
        return {"doing": self.partner.sentence, "phase": phase, "shelter": night, **found}

    def everything(self) -> dict[str, Any]:
        worm = BOSS_PHASES | {"health": KINDS["gnaw"].health}
        blocks = {"placeable": list(PLACEABLE), "food": list(FOOD)}
        rules = {"reach": REACH, "strike": STRIKE, "worm": worm} | blocks
        return {"film": self.recorder.film(), "bot": self.bot_name, "rules": rules, "news": self.news()} | {
            "can_pair": self.can_pair
        }

    def film_page(self) -> bytes:
        who = (
            f"Played by {self.bot_name}"
            if self.bot_name
            else ("Played by hand, together with our bot" if self.partner else "Played by hand")
        )
        return build_page(json.dumps(self.recorder.film()).encode(), who).encode()


class LocalServer(ThreadingHTTPServer):
    """Listens on this machine only."""

    daemon_threads = True

    def __init__(self, port: int, handler: type[BaseHTTPRequestHandler]) -> None:
        super().__init__((HOST, port), handler)
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}


class LocalHandler(BaseHTTPRequestHandler):
    server: LocalServer
    timeout = 10

    def _is_local(self) -> bool:
        """Refuse other sites' pages, including ones whose domain was pointed at this machine."""
        origin = self.headers.get("Origin")
        local = self.headers.get("Host") in self.server.hosts
        if local and (origin is None or origin in {f"http://{host}" for host in self.server.hosts}):
            return True
        self._send_error(HTTPStatus.FORBIDDEN, "only this machine's own page may use this server")
        return False

    def _send_json(self, data: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(status, "application/json", json.dumps(data, separators=(",", ":")).encode())

    def _send_error(self, status: HTTPStatus, message: str) -> None:
        self._send_json({"error": message}, status)

    def _send(self, status: HTTPStatus, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a line per step is noise."""


class LiveServer(LocalServer):
    def __init__(self, port: int, session: Session) -> None:
        super().__init__(port, Handler)
        self.session = session
        self.lock = Lock()


class Handler(LocalHandler):
    server: LiveServer

    def do_GET(self) -> None:
        if not self._is_local():
            return
        session, path = self.server.session, urlsplit(self.path).path
        if path == "/":
            self._send(HTTPStatus.OK, "text/html; charset=utf-8", session.page().encode())
            return
        with self.server.lock:
            if path == "/api/state":
                body, kind = json.dumps(session.everything()).encode(), "application/json"
            elif path in ("/film", "/api/film"):
                body, kind = session.film_page(), "text/html; charset=utf-8"
            elif path == "/film.json":
                body, kind = json.dumps(session.recorder.film()).encode(), "application/json"
            else:
                body, kind = b"", ""
        if kind:
            self._send(HTTPStatus.OK, kind, body)
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")

    def do_POST(self) -> None:
        # The body may be left unread on an error, so do not reuse the connection.
        self.close_connection = True
        if not self._is_local():
            return
        try:
            data = self._read_json()
            with self.server.lock:
                answer = self._answer(urlsplit(self.path).path, data)
        except (ValueError, TypeError) as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))
            return
        if answer is None:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")
        else:
            self._send_json(answer)

    def _answer(self, path: str, data: dict[str, Any]) -> dict[str, Any] | None:
        session = self.server.session
        if path == "/api/new":
            seed = data.get("seed")
            if seed is None:
                seed = random.randrange(SEEDS)
            if type(seed) is not int or not 0 <= seed < SEEDS:
                raise ValueError(f"seed must be a whole number from 0 to {SEEDS - 1}")
            together = data.get("together", session.partner is not None)
            if type(together) is not bool:
                raise ValueError("together must be true or false")
            session.restart(seed, together=together)
            return session.everything()
        if path == "/api/step":
            name, args = data.get("name"), data.get("args") or {}
            if not isinstance(name, str) or not isinstance(args, dict):
                raise ValueError('expected {"name": string, "args": object}')
            if session.game.status != "playing":
                return {"frames": [], "news": session.news()}
            return {"frames": [session.step(name, args)], "news": session.news()}
        if path == "/api/wait":
            return {"frames": session.wait(self._steps(data)), "news": session.news()}
        if path == "/api/bot":
            return {"frames": session.play_bot(self._steps(data)), "news": session.news()}
        return None

    @staticmethod
    def _steps(data: dict[str, Any]) -> int:
        steps = data.get("steps", 1)
        if type(steps) is not int or not 1 <= steps <= BOT_STEPS:
            raise ValueError(f"steps must be a whole number from 1 to {BOT_STEPS}")
        return steps

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= MAX_BODY:
            raise ValueError(f"expected a JSON body of at most {MAX_BODY} bytes")
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data


def make_server(
    port: int, seed: int | None = None, bot: Path | None = None, *, together: bool = False
) -> LiveServer:
    seed = random.randrange(SEEDS) if seed is None else seed
    session = Session(seed, load_bot(bot), bot.name) if bot else Session(seed, together=together)
    return LiveServer(port, session)


def serve(
    port: int = DEFAULT_PORT, seed: int | None = None, bot: Path | None = None, *, together: bool = False
) -> None:
    run(lambda: make_server(port, seed, bot, together=together), port)


def run(make: Callable[[], LiveServer], port: int) -> None:
    try:
        server = make()
    except (OSError, OverflowError) as error:
        why = getattr(error, "strerror", None) or "it must be from 0 to 65535"
        sys.exit(f"cannot use port {port}: {why}. Try another with --port.")
    with server:
        print(f"Deeproot is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--seed", type=int, help="default: any")
    parser.add_argument(
        "--bot", type=Path, help="a Python file with a class Bot, to watch instead of playing"
    )
    parser.add_argument("--together", action="store_true", help="play with our bot beside you")
    args = parser.parse_args()
    if args.bot and args.together:
        parser.error("--bot plays alone. Leave it out to play together")
    serve(args.port, args.seed, args.bot, together=args.together)


if __name__ == "__main__":
    main()
