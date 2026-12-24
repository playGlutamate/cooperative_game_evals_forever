"""A local web server for the page. The page grows the carrot itself, so there is nothing to ask but files."""

from __future__ import annotations

import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from evercarrot.env import TRAINED

WEB = Path(__file__).resolve().parent.parent / "web"
HOST = "127.0.0.1"
DEFAULT_PORT = 8000
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
}


class GameServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int = DEFAULT_PORT) -> None:
        super().__init__((HOST, port), Handler)
        # Every file the server may send. Requests are looked up here, never joined onto a path.
        self.files = {f"/{path.name}": path for path in WEB.iterdir() if path.suffix in CONTENT_TYPES}
        self.files |= {"/": WEB / "index.html", "/net.json": TRAINED}
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}


class Handler(BaseHTTPRequestHandler):
    server: GameServer
    timeout = 10

    def do_GET(self) -> None:
        file = self.server.files.get(urlsplit(self.path).path)
        if self.headers.get("Host") not in self.server.hosts:
            self._send(HTTPStatus.FORBIDDEN, "text/plain", b"only this machine may use this server")
        elif file is None:
            self._send(HTTPStatus.NOT_FOUND, "text/plain", b"not found")
        else:
            self._send(HTTPStatus.OK, CONTENT_TYPES[file.suffix], file.read_bytes())

    def _send(self, status: HTTPStatus, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a line per file is noise."""


def serve(port: int = DEFAULT_PORT) -> None:
    try:
        server = GameServer(port)
    except OSError as error:
        sys.exit(f"cannot use port {port}: {error.strerror}. Try another with --port.")
    with server:
        print(f"Evercarrot is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
