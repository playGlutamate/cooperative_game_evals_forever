"""HUSH for two to four people, each on a phone or in a browser window: `play.py --crew`.

Unlike the other pages here, this one can be reached from the local network, so it asks for more. A visitor
needs the code in the invitation link to join, and gets a key that every later request must carry.
"""

from __future__ import annotations

import argparse
import contextlib
import hmac
import json
import secrets
import socket
import sys
import time
from collections import Counter
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Condition, Lock
from typing import Any

from crew.room import Room, RoomError
from interfaces.serialization import JsonObject

HERE = Path(__file__).resolve().parent
THIS_MACHINE = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_BODY = 4096
CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # none that look alike
CODE_LENGTH = 8
WAIT_SECONDS = 8.0
WRONG_CODE_DELAY = 0.5
# Connections come before the code, so strangers can open them too. These limits keep room for the crew, and
# the total stays below the 256 open files that some systems allow.
CONNECTIONS_EACH = 40
CONNECTIONS_ALL = 160
REQUEST_SECONDS = 10.0  # for a whole request to arrive, however slowly it drips
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}
POLICY = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src data:"


SHARED = ("ending.css", "ending.js", "render.js", "screens.js", "sound.js")


def static_files() -> dict[str, Path]:
    """Every file the server may send. Requests are looked up here, never joined onto a path."""
    files = {f"/{path.name}": path for path in (HERE / "web").iterdir() if path.suffix in CONTENT_TYPES}
    # The cave and the sounds and the ending are those of the game for one.
    files |= {f"/{name}": HERE.parent / "web" / name for name in SHARED}
    files["/"] = files["/index.html"]
    return files


def network_address() -> str | None:
    """This machine's address in the local network. Nothing is sent: the system only picks a route."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))
        except OSError:
            return None
        address = str(probe.getsockname()[0])
    return None if address.startswith("127.") or address == "0.0.0.0" else address


class CrewServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int = DEFAULT_PORT, address: str | None = None) -> None:
        """Open to this machine only, or to the network as well when `address` is given."""
        super().__init__(("" if address else THIS_MACHINE, port), Handler)
        self.room = Room()
        self.changed = Condition()
        self.code = "".join(secrets.choice(CODE_LETTERS) for _ in range(CODE_LENGTH))
        self.files = static_files()
        names = [THIS_MACHINE, "localhost", *([address] if address else [])]
        self.hosts = {f"{name}:{self.server_port}" for name in names}
        self._gate = Lock()
        self._open: Counter[str] = Counter()
        self._arriving: dict[socket.socket, float] = {}
        self.link = f"http://{address or THIS_MACHINE}:{self.server_port}/?code={self.code}"

    def process_request(self, request: Any, client_address: Any) -> None:
        """Turn a connection away before it costs a thread, if its address or everybody has too many."""
        address = client_address[0]
        with self._gate:
            full = self._open[address] >= CONNECTIONS_EACH or self._open.total() >= CONNECTIONS_ALL
            if not full:
                self._open[address] += 1
                self._arriving[request] = time.monotonic()
        if full:
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except RuntimeError:  # no thread could be started
            self._forget(request, address)
            raise

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._forget(request, client_address[0])

    def _forget(self, request: Any, address: str) -> None:
        with self._gate:
            self._arriving.pop(request, None)
            self._open[address] -= 1
            if not self._open[address]:
                del self._open[address]

    def has_arrived(self, request: Any) -> None:
        with self._gate:
            self._arriving.pop(request, None)

    def service_actions(self) -> None:
        """Runs twice a second: hang up on requests that take too long to arrive."""
        overdue = time.monotonic() - REQUEST_SECONDS
        with self._gate:
            late = [request for request, began in self._arriving.items() if began < overdue]
            for request in late:
                del self._arriving[request]
        for request in late:
            with contextlib.suppress(OSError):
                request.shutdown(socket.SHUT_RDWR)

    def handle_error(self, request: Any, client_address: Any) -> None:
        """A phone that goes to sleep drops its connection. That is not worth a stack trace."""
        if not isinstance(sys.exception(), ConnectionError | TimeoutError):
            super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    server: CrewServer
    timeout = 30

    def do_GET(self) -> None:
        self.server.has_arrived(self.connection)
        if not self._host_is_ours():
            return
        if file := self.server.files.get(self._path()):
            self._send(HTTPStatus.OK, CONTENT_TYPES[file.suffix], file.read_bytes())
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")

    def do_POST(self) -> None:
        # The body may be left unread on an error, so do not reuse the connection.
        self.close_connection = True
        if not self._host_is_ours():
            return
        path = self._path()
        token: Any = None
        try:
            data = self._read_json()
            if path == "/api/join":
                self._join(data)
                return
            token = data.get("key")
            with self.server.changed:
                if not self.server.room.knows(token):
                    self._send_error(HTTPStatus.FORBIDDEN, "Please join again.")
                    return
                self.server.room.touch(token)
            if path == "/api/view":
                self._send_json(self._wait_for_news(token, data.get("version")))
            elif path == "/api/story":
                with self.server.changed:
                    if self.server.room.is_agent(token):
                        raise RoomError("An agent is not told what people said.")
                    story = list(self.server.room.story())
                self._send_json({"story": story})
            elif path == "/api/leave":
                with self.server.changed:
                    self.server.room.leave(token)
                    self.server.changed.notify_all()
                self._send_json({})
            elif action := self._actions(token, data).get(path):
                with self.server.changed:
                    action()
                    view = self.server.room.view(token)
                    self.server.changed.notify_all()
                self._send_json(view)
            else:
                self._send_error(HTTPStatus.NOT_FOUND, "not found")
        except ValueError as error:
            # `RoomError` and unreadable JSON. Both are the visitor's to correct.
            text = str(error) if isinstance(error, RoomError) else "unreadable request"
            if self.server.room.is_agent(token):
                text = "refused"  # the reasons can hold people's names
            self._send_error(HTTPStatus.BAD_REQUEST, text)

    def _actions(self, token: str, data: JsonObject) -> dict[str, Callable[[], None]]:
        room, station = self.server.room, data.get("station")
        return {
            "/api/sit": lambda: room.sit(token, station),
            "/api/give": lambda: room.give(token, station, data.get("to")),
            "/api/start": lambda: room.start(token, data.get("cave")),
            "/api/say": lambda: room.say(token, data.get("text")),
            "/api/ping": lambda: room.ping(token),
            "/api/plan": lambda: room.plan(token, station, data.get("value")),
            "/api/ready": lambda: room.ready(token, station, is_ready=data.get("ready") is True),
        }

    def _join(self, data: JsonObject) -> None:
        given = data.get("code")
        known = isinstance(given, str) and hmac.compare_digest(
            given.strip().upper().encode(), self.server.code.encode()
        )
        if not known:
            time.sleep(WRONG_CODE_DELAY)  # guessing must be slow
            self._send_error(HTTPStatus.FORBIDDEN, "That is not the code of this submarine.")
            return
        with self.server.changed:
            token = self.server.room.join(data.get("name"), agent=data.get("agent") is True)
            self.server.changed.notify_all()
        self._send_json({"key": token, "link": self.server.link})

    def _wait_for_news(self, token: str, version: object) -> JsonObject:
        """Answers at once if this person has not seen the latest, and otherwise when something changes."""
        room = self.server.room
        with self.server.changed:
            self.server.changed.wait_for(lambda: room.version != version, timeout=WAIT_SECONDS)
            if not room.knows(token):
                raise RoomError("You have left.")
            return room.view(token)

    def _path(self) -> str:
        return self.path.partition("?")[0]

    def _host_is_ours(self) -> bool:
        """Refuse other sites' pages, including ones whose domain was pointed at this machine."""
        origin = self.headers.get("Origin")
        known = self.headers.get("Host") in self.server.hosts
        if known and (origin is None or origin in {f"http://{host}" for host in self.server.hosts}):
            return True
        self._send_error(HTTPStatus.FORBIDDEN, "use the link that the server printed")
        return False

    def _read_json(self) -> JsonObject:
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= MAX_BODY:
            raise ValueError("bad length")
        try:
            body = self.rfile.read(length)
            self.server.has_arrived(self.connection)
            data = json.loads(body)
        except RecursionError as error:
            raise ValueError("nested too deep") from error
        if not isinstance(data, dict):
            raise ValueError("not an object")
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
        self.send_header("Referrer-Policy", "no-referrer")  # the link holds the code
        self.send_header("Content-Security-Policy", POLICY)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a line per request is noise."""


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="play.py --crew", description="Crew the submarine with friends.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--local", action="store_true", help="only browser windows on this machine")
    args = parser.parse_args(argv)
    address = None if args.local else network_address()
    try:
        server = CrewServer(args.port, address)
    except OSError as error:
        sys.exit(f"cannot use port {args.port}: {error.strerror}. Try another with --port.")
    with server:
        print(f"HUSH is ready for a crew of two to four:\n\n  {server.link}\n")
        if address:
            print(
                "Open it here and scan the picture with a phone, or send the link to people in this network."
            )
            print("Only people with the link can join. If a phone cannot open it, look for a firewall.")
        else:
            print("Open it in one browser window for each person. Other machines cannot reach it.")
        print("Ctrl+C stops it.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    main()
