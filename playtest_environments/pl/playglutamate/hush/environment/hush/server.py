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

from hush.env import ROOT, STATIONS, HushEnv
from hush.screens import felt, screen
from interfaces.environment import Action
from interfaces.serialization import JsonObject

HOST = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_BODY = 4096
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}


def static_files() -> dict[str, Path]:
    """Every file the server may send. Requests are looked up here, never joined onto a path."""
    files = {f"/{path.name}": path for path in (ROOT / "web").iterdir() if path.suffix in CONTENT_TYPES}
    files["/"] = files["/index.html"]
    return files


def parse_action(data: JsonObject) -> Action:
    name, args = data.get("name"), data.get("args", {})
    if not isinstance(name, str) or not isinstance(args, dict):
        raise ValueError('expected {"name": string, "args": object}')
    return Action(name, args=args)


def view(env: HushEnv) -> JsonObject:
    """The whole truth, for the renderer, and what each station's screen says about it."""
    return {
        "state": env.state(),
        "screens": {s.value: screen(env.level, env.dive, s) for s in STATIONS},
        "felt": felt(env.dive),
    }


def demo() -> list[JsonObject]:
    """The recorded dive in `web/demo.json`, played through the engine."""
    env = HushEnv()
    shown: list[JsonObject] = [{"state": env.state(), "name": "start", "message": "", "felt": []}]
    for entry in json.loads((ROOT / "web" / "demo.json").read_text(encoding="utf-8")):
        env.step(Action(entry["name"], args=entry["args"]))
        shown.append(
            {
                "state": env.state(),
                "name": entry["name"],
                "message": entry["message"],
                "felt": felt(env.dive) if entry["name"] == "steer" else [],
            }
        )
    return shown


class GameServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int = DEFAULT_PORT) -> None:
        super().__init__((HOST, port), Handler)
        self.env = HushEnv()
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
                shown = view(self.server.env)
            self._send_json(shown)
        elif path == "/api/demo":
            self._send_json({"steps": demo()})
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
                shown = view(self.server.env)
            self._send_json(shown)
        elif path == "/api/step":
            self._step()
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")

    def _step(self) -> None:
        try:
            action = parse_action(self._read_json())
            with self.server.lock:
                result = self.server.env.step(action)
                shown = view(self.server.env)
        except ValueError as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))
            return
        self._send_json({**shown, "changed": result.changed, "message": result.message})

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
        print(f"HUSH is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    serve(parser.parse_args().port)
