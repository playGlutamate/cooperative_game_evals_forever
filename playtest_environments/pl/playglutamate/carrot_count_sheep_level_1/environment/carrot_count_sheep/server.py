"""A local web server for one game. Python owns the rules; the page only sends actions and draws states."""

from __future__ import annotations

import argparse
import json
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from carrot_count_sheep.attempts import comparison
from carrot_count_sheep.env import LEVEL_1, ROOT, CarrotCountSheepEnv
from interfaces.environment import Action
from interfaces.serialization import JsonObject

HOST = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_BODY = 4096
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".png": "image/png",
}


def static_files() -> dict[str, Path]:
    """Every file the server may send. Requests are looked up here, never joined onto a path."""
    files = {f"/{path.name}": path for path in (ROOT / "web").iterdir() if path.suffix in CONTENT_TYPES}
    files |= {f"/assets/{path.name}": path for path in (ROOT / "assets").glob("*.png")}
    files["/"] = files["/index.html"]
    return files


def credits(level: Path) -> JsonObject:
    """The title and author that a level file names in its `; title=` and `; by=` lines."""
    found = {"title": "", "by": ""}
    for line in level.read_text(encoding="utf-8").splitlines():
        key, _, value = line.lstrip("; ").partition("=")
        if line.startswith(";") and key.strip() in found:
            found[key.strip()] = value.strip()
    return dict(found)


def parse_action(data: JsonObject) -> Action:
    name, player = data.get("name"), data.get("player", 0)
    if not isinstance(name, str) or type(player) is not int:
        raise ValueError('expected {"name": string, "player": integer}')
    return Action(name, player)


class GameServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int = DEFAULT_PORT) -> None:
        super().__init__((HOST, port), Handler)
        self.env = CarrotCountSheepEnv()
        self.lock = Lock()
        self.files = static_files()
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}


class Handler(BaseHTTPRequestHandler):
    server: GameServer
    timeout = 10

    def do_GET(self) -> None:
        if not self._is_local():
            return
        path = urlsplit(self.path).path
        if path == "/api/state":
            with self.server.lock:
                state = self.server.env.view()
            self._send_json(state)
        elif path == "/api/level":
            self._send_json(credits(self.server.env.level))
        elif path == "/api/attempts":
            is_level_1 = self.server.env.level == LEVEL_1  # Nobody has attempted any other level.
            self._send_json(comparison() if is_level_1 else {"shortest": None, "models": []})
        elif path == "/api/frame.png":
            with self.server.lock:
                frame = self.server.env.render_png()
            self._send(HTTPStatus.OK, "image/png", frame)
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
                state = self.server.env.view()
            self._send_json(state)
        elif path == "/api/step":
            self._step()
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")

    def _step(self) -> None:
        try:
            action = parse_action(self._read_json())
            with self.server.lock:
                changed = self.server.env.step(action).changed
                state = self.server.env.view()
        except ValueError as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))
            return
        self._send_json({"state": state, "changed": changed})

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
        """Stay quiet: a line per move is noise."""


def serve(port: int = DEFAULT_PORT) -> None:
    try:
        server = GameServer(port)
    except OSError as error:
        sys.exit(f"cannot use port {port}: {error.strerror}. Try another with --port.")
    with server:
        print(f"Carrot Count Sheep is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    serve(parser.parse_args().port)
