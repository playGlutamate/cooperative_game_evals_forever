"""Wickerwood in the browser. Python owns the rules; the page draws `view()` and sends the number of a pick.

python3 server.py --port 8000 --seed 7
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from typing import Any
from urllib.parse import urlsplit

WEB = Path(__file__).resolve().parent
REPOSITORY = next(p for p in WEB.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(p) for p in (WEB, WEB.parent, REPOSITORY) if str(p) not in sys.path]

from view import book, view  # noqa: E402
from wickerwood.engine import Game  # noqa: E402

HOST = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_BODY = 1024
SEEDS = 1_000_000
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/art.js": ("art.js", "text/javascript; charset=utf-8"),
    "/page.js": ("page.js", "text/javascript; charset=utf-8"),
    "/walk.js": ("walk.js", "text/javascript; charset=utf-8"),
    "/start.js": ("start.js", "text/javascript; charset=utf-8"),
}
POLICY = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'"


class WoodServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, seed: int | None = None) -> None:
        super().__init__((HOST, port), Handler)
        self.lock = Lock()
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}
        self.start(seed)

    def start(self, seed: int | None = None) -> None:
        """The seed gives away the order of the cards, so it stays here. The terminal shows it."""
        self.seed = random.randrange(SEEDS) if seed is None else seed
        self.game = Game(self.seed)
        self.run = random.getrandbits(32)  # tells the page that this is another game


class Handler(BaseHTTPRequestHandler):
    server: WoodServer
    timeout = 10
    policy: str | None = POLICY

    def do_GET(self) -> None:
        if not self._is_local():
            return
        path = urlsplit(self.path).path
        if path in FILES:
            name, kind = FILES[path]
            self._send(HTTPStatus.OK, kind, (WEB / name).read_bytes())
        elif path == "/api/view":
            with self.server.lock:
                self._send_json(self._told())
        elif path == "/api/book":
            self._send_json(book())
        else:
            self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        # The body may be left unread on an error, so do not reuse the connection.
        self.close_connection = True
        if not self._is_local():
            return
        try:
            data, path = self._read_json(), urlsplit(self.path).path
            with self.server.lock:
                if path == "/api/pick":
                    self._pick(data.get("number"))
                elif path == "/api/new":
                    self.server.start()
                    print(f"A new wood: seed {self.server.seed}", flush=True)
                else:
                    self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
                    return
                self._send_json(self._told())
        except ValueError as error:
            self._send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)

    def _pick(self, number: object) -> None:
        options = self.server.game.options()
        if type(number) is not int or not 1 <= number <= len(options):
            raise ValueError("there is no such option")
        self.server.game.pick(options[number - 1])

    def _told(self) -> dict[str, Any]:
        return view(self.server.game) | {"run": self.server.run}

    def _is_local(self) -> bool:
        """Refuse other sites' pages, including ones whose domain was pointed at this machine."""
        origin = self.headers.get("Origin")
        local = self.headers.get("Host") in self.server.hosts
        if local and (origin is None or origin in {f"http://{host}" for host in self.server.hosts}):
            return True
        self._send_json({"error": "only this machine's own page may use this server"}, HTTPStatus.FORBIDDEN)
        return False

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= MAX_BODY:
            raise ValueError(f"expected a JSON body of at most {MAX_BODY} bytes")
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data

    def _send_json(self, data: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(status, "application/json", json.dumps(data, separators=(",", ":")).encode())

    def _send(self, status: HTTPStatus, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.policy:
            self.send_header("Content-Security-Policy", self.policy)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a line per pick is noise."""


def serve(port: int = DEFAULT_PORT, seed: int | None = None) -> None:
    try:
        server = WoodServer(port, seed)
    except (OSError, OverflowError) as error:
        why = getattr(error, "strerror", None) or "it must be from 0 to 65535"
        sys.exit(f"cannot use port {port}: {why}. Try another with --port.")
    with server:
        print(f"Wickerwood is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        print(f"Seed {server.seed}, which the page does not know", flush=True)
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
    args = parser.parse_args()
    serve(args.port, args.seed)


if __name__ == "__main__":
    main()
