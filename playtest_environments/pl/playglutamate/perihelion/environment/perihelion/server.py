"""A local web server for one game. Python owns the physics; the page sends launches and plays them back."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from interfaces.environment import Action
from interfaces.serialization import JsonObject
from perihelion.env import LEVELS, ROOT, PerihelionEnv, flight
from perihelion.render import planet, sky, to_png

HOST = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_BODY = 4096
# The first throw at each level is ready to go. It threads some rings and narrowly misses another, so the next
# one is hard to resist. The page has its flight at once, on the site even before Python has loaded.
FIRST_AIMS = {1: (338.0, 10.0), 2: (55.0, 21.0), 3: (326.0, 53.0)}
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}


def pictures() -> dict[str, Callable[[], bytes]]:
    """Skies and planets, drawn when first asked for."""
    found: dict[str, Callable[[], bytes]] = {}
    for number, level in enumerate(LEVELS, 1):
        found[f"/sky/{number}.png"] = partial(lambda name: to_png(sky(name)), level.name)
        for body in level.bodies:
            look, radius = body.look, round(body.radius)
            found[f"/planet/{look}.png"] = partial(lambda a, b: to_png(planet(a, b)), look, radius * 2)
    return found


def level_json(number: int) -> JsonObject:
    level = LEVELS[number - 1]
    bodies: list[JsonObject] = []
    for body in level.bodies:
        place: JsonObject = {"x": body.x, "y": body.y}
        if o := body.orbit:
            place = {"orbit": {"x": o.x, "y": o.y, "radius": o.radius, "phase": o.phase, "period": o.period}}
        bodies.append({**place, "radius": body.radius, "mass": body.mass, "look": body.look})
    return {
        "title": level.title,
        "count": len(LEVELS),
        "start": list(level.start),
        "bodies": bodies,
        "rings": [[r.x, r.y, r.radius] for r in level.rings],
    }


def flight_json(level: int, angle: float, power: float) -> JsonObject:
    result = flight(level - 1, angle, power)
    return {
        "angle": angle,
        "power": power,
        "path": [[round(x, 1), round(y, 1)] for x, y in result.path],
        "rings": [list(pair) for pair in result.rings],
        "end": result.end.value,
    }


class GameServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int = DEFAULT_PORT, first_level: int = 1) -> None:
        super().__init__((HOST, port), Handler)
        self.env = PerihelionEnv(first_level)
        self.lock = Lock()
        # Pictures take a moment to draw, and must not hold up the game.
        self.brush = Lock()
        # Every file the server may send. Requests are looked up here, never joined onto a path.
        self.files: dict[str, Path] = {
            f"/{path.name}": path for path in (ROOT / "web").iterdir() if path.suffix in CONTENT_TYPES
        }
        self.files["/"] = self.files["/index.html"]
        self.pictures = pictures()
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}

    def view(self) -> JsonObject:
        state = self.env.state()
        level = state["level"]
        untouched = all(launch["level"] != level for launch in state["launches"])
        first = flight_json(level, *FIRST_AIMS[level]) if untouched else None
        return {"state": state, "level": level_json(level), "first": first}


class Handler(BaseHTTPRequestHandler):
    server: GameServer
    timeout = 10

    def do_GET(self) -> None:
        if not self._is_local():
            return
        path = urlsplit(self.path).path
        if path == "/api/state":
            with self.server.lock:
                view = self.server.view()
            self._send_json(view)
        elif path == "/api/frame.png":
            with self.server.lock:
                frame = self.server.env.render_png()
            self._send(HTTPStatus.OK, "image/png", frame)
        elif picture := self.server.pictures.get(path):
            with self.server.brush:
                body = picture()
            self._send(HTTPStatus.OK, "image/png", body)
        elif file := self.server.files.get(path):
            self._send(HTTPStatus.OK, CONTENT_TYPES[file.suffix], file.read_bytes())
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")

    def do_POST(self) -> None:
        # The body may be left unread on an error, so do not reuse the connection.
        self.close_connection = True
        if not self._is_local():
            return
        path = urlsplit(self.path).path
        if path == "/api/reset":
            with self.server.lock:
                self.server.env.reset()
                view = self.server.view()
            self._send_json(view)
        elif path == "/api/step":
            self._step()
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")

    def _step(self) -> None:
        try:
            action = parse_action(self._read_json())
            with self.server.lock:
                result = self.server.env.step(action)
                view = self.server.view()
        except ValueError as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))
            return
        flown = None
        if action.name == "launch" and result.changed:
            last = result.state["launches"][-1]
            flown = flight_json(last["level"], last["angle"], last["power"])
        self._send_json({**view, "changed": result.changed, "message": result.message, "flight": flown})

    def _is_local(self) -> bool:
        """Refuse other sites' pages, including ones whose domain was pointed at this machine."""
        origin = self.headers.get("Origin")
        local_host = self.headers.get("Host") in self.server.hosts
        if local_host and (origin is None or origin in {f"http://{host}" for host in self.server.hosts}):
            return True
        self._send_error(HTTPStatus.FORBIDDEN, "only this machine's own page may use this server")
        return False

    def _read_json(self) -> JsonObject:
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= MAX_BODY:
            raise ValueError(f"expected a JSON body of at most {MAX_BODY} bytes")
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data

    def _send_json(self, data: JsonObject, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(status, "application/json", json.dumps(data).encode())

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
        """Stay quiet: a line per launch is noise."""


def parse_action(data: JsonObject) -> Action:
    name, args = data.get("name"), data.get("args", {})
    if not isinstance(name, str) or not isinstance(args, dict):
        raise ValueError('expected {"name": string, "args": object}')
    return Action(name, args=args)


def serve(port: int = DEFAULT_PORT, first_level: int = 1) -> None:
    try:
        server = GameServer(port, first_level)
    except OSError as error:
        sys.exit(f"cannot use port {port}: {error.strerror}. Try another with --port.")
    with server:
        print(f"Perihelion is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
