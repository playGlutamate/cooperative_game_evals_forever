"""A local web server for one battle. The page only sends buttons and shows what comes back."""

from __future__ import annotations

import json
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from dendrology_battle.cartridge import CHOICES, ROM
from dendrology_battle.emulator import Key
from dendrology_battle.env import BUTTONS
from dendrology_battle.live import END, LiveGame
from interfaces.environment import Status
from interfaces.serialization import JsonObject

HOST = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_BODY = 1024
WEB = Path(__file__).resolve().parent.parent / "web"
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}


def static_files() -> dict[str, Path]:
    """Every file the server may send. Requests are looked up here, never joined onto a path."""
    files = {f"/{path.name}": path for path in WEB.iterdir() if path.suffix in CONTENT_TYPES}
    files["/"] = files["/index.html"]
    return files


class GameServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, game: LiveGame, port: int = DEFAULT_PORT) -> None:
        super().__init__((HOST, port), Handler)
        self.game = game
        self.files = static_files()
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}


class Handler(BaseHTTPRequestHandler):
    server: GameServer
    timeout = 10

    def do_GET(self) -> None:
        if not self._is_local():
            return
        if file := self.server.files.get(urlsplit(self.path).path):
            self._send(HTTPStatus.OK, CONTENT_TYPES[file.suffix], file.read_bytes())
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")

    def do_POST(self) -> None:
        # The body may be left unread on an error, so do not reuse the connection.
        self.close_connection = True
        if not self._is_local():
            return
        actions = {"/api/watch": self._watch, "/api/keys": self._keys, "/api/choose": self._choose}
        action = actions.get(urlsplit(self.path).path)
        if action is None:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")
            return
        try:
            action(self._read_json())
        except ValueError as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))

    def _watch(self, data: JsonObject) -> None:
        """An endless answer: the packets of `live.pack`, one a frame, until the battle is over."""
        player = _integer(data, "player")
        packets = self.server.game.watch(player)
        try:
            self._send_headers(HTTPStatus.OK, "application/octet-stream")
            while (packet := packets.get()) is not END:
                self.wfile.write(packet)
        except OSError:
            return  # The page was closed or reloaded.
        finally:
            self.server.game.leave(player, packets)

    def _keys(self, data: JsonObject) -> None:
        held = data.get("held")
        if not isinstance(held, list) or not all(isinstance(name, str) and name in BUTTONS for name in held):
            raise ValueError(f'expected {{"held": [...]}} with any of {", ".join(BUTTONS)}')
        keys = Key.NONE
        for name in held:
            keys |= BUTTONS[name]
        self.server.game.hold(keys)
        self._send_json({})

    def _choose(self, data: JsonObject) -> None:
        choice = _integer(data, "choice")
        if choice not in CHOICES:
            raise ValueError(f"expected a choice from {CHOICES[0]} to {CHOICES[-1]}")
        self._send_json({"taken": self.server.game.choose(choice)})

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
        self._send_headers(status, content_type, len(body))
        self.wfile.write(body)

    def _send_headers(self, status: HTTPStatus, content_type: str, length: int | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a line per button is noise."""


def _integer(data: JsonObject, name: str) -> int:
    value = data.get(name)
    if type(value) is not int:
        raise ValueError(f'expected {{"{name}": integer}}')
    return value


def serve(port: int = DEFAULT_PORT, *, versus: bool = False, seed: int = 0, rom: Path = ROM) -> Status | None:
    """Blocks until the battle is over. None if it was stopped before."""
    game = LiveGame(rom, versus=versus, seed=seed)
    try:
        server = GameServer(game, port)
    except OSError as error:
        sys.exit(f"cannot use port {port}: {error.strerror}. Try another with --port.")
    with server:
        address = f"http://{HOST}:{server.server_port}"
        print(f"The Eastern white pine plays at {address} (Ctrl+C stops the game)", flush=True)
        if versus:
            print(
                f"The Ginkgo plays at {address}/?player=1. The battle starts once both are open.", flush=True
            )
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            return game.run()
        except KeyboardInterrupt:
            print()
            return None
        finally:
            server.shutdown()
