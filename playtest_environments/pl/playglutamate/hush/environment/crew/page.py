"""The page for one person: the game's own server, and a dive with three scripted mates.

It answers at once and never waits, so that it also runs inside a browser tab, where nothing can wait.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from http import HTTPStatus
from urllib.parse import urlsplit

from hush.server import DEFAULT_PORT, HOST, GameServer, Handler

from crew.alone import Alone
from crew.room import RoomError
from interfaces.serialization import JsonObject

DESK = "/api/mates/"


class PageServer(GameServer):
    def __init__(self, port: int = DEFAULT_PORT) -> None:
        super().__init__(port)
        self.RequestHandlerClass = PageHandler
        self.alone: Alone | None = None


class PageHandler(Handler):
    server: PageServer

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if not path.startswith(DESK):
            super().do_POST()
            return
        self.close_connection = True
        if not self._is_local():
            return
        try:
            body = self._read_json()
            with self.server.lock:
                answer = self._mates(path.removeprefix(DESK), body.get("value"))
        except ValueError as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))
            return
        self._send_json(answer)

    def _mates(self, what: str, value: object) -> JsonObject:
        """The page is told what the player's station knows, and the whole cave only when the dive is over."""
        if what == "start":
            asked = value if isinstance(value, dict) else {"station": value}
            self.server.alone = Alone(asked.get("station"), asked.get("cave"))
        alone = self.server.alone
        if alone is None:
            raise RoomError("There is no dive now.")
        if what == "story":
            return {"story": alone.room.story()}
        orders: dict[str, Callable[[], None]] = {
            "start": lambda: None,
            "ping": alone.ping,
            "decoy": lambda: alone.decoy(value),
            "gear": lambda: alone.gear(value),
            "stay": lambda: alone.stay(value),
            "go": lambda: alone.go(value),
        }
        if what not in orders:
            raise RoomError("There is no such order.")
        if what != "start" and not alone.diving:
            raise RoomError("There is no dive now.")
        orders[what]()
        return alone.view()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="hush", description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="port for the playable page")
    port = parser.parse_args(argv).port
    try:
        server = PageServer(port)
    except OSError as error:
        sys.exit(f"cannot use port {port}: {error.strerror}. Try another with --port.")
    with server:
        print(f"HUSH is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
