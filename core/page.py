"""A browser page for any game that can draw itself: its picture, a button per action, and the arrow keys.

A game starts with this and can replace it later with a page of its own. Only this machine can connect.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

from interfaces import Action, GameEnvironment, Status
from interfaces.serialization import JsonObject

HOST = "127.0.0.1"
MAX_BODY = 4096

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>TITLE</title>
<style>
:root { color-scheme: light dark }
body { font: 16px system-ui, sans-serif; max-width: 640px; margin: 2rem auto; padding: 0 1rem }
img { width: 100%; image-rendering: pixelated; border-radius: 8px }
pre { white-space: pre-wrap; overflow-wrap: anywhere }
details { margin-top: 1rem }
button { font: inherit; padding: .5rem 1rem; margin: .25rem .25rem 0 0 }
</style></head><body>
<h1>TITLE</h1>
<img id="picture" alt="The game"><p id="status" role="status"></p><div id="buttons"></div>
<pre id="state" hidden></pre>
<details id="moves" hidden><summary></summary><pre></pre></details>
<script>
const keys = {ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right"};
let actions = [], shown = 0;
// A game that cannot draw itself yet shows its state in words.
document.getElementById("picture").onerror = () => {
  document.getElementById("picture").hidden = true;
  document.getElementById("state").hidden = false;
};
function show(reply) {
  document.getElementById("picture").src = "/api/frame.png?" + shown++;
  document.getElementById("state").textContent = JSON.stringify(reply.state);
  const moves = document.getElementById("moves"), won = reply.status === "won";
  moves.hidden = !reply.moves.length;
  moves.open = moves.open || won;
  moves.querySelector("summary").textContent = won ? "You won with these moves" : "Your moves";
  moves.querySelector("pre").textContent =
    JSON.stringify([{player: 0, tool: "act", arguments: {actions: reply.moves}}]);
  document.getElementById("status").textContent = [reply.status, reply.message].filter(Boolean).join(": ");
}
async function send(path, body) {
  const reply = await fetch(path, {method: "POST", body: JSON.stringify(body)});
  show(await reply.json());
}
function button(label, act) {
  const b = document.createElement("button");
  b.textContent = label;
  b.onclick = act;
  document.getElementById("buttons").append(b);
}
fetch("/api/state").then(r => r.json()).then(reply => {
  actions = reply.actions;
  for (const name of actions) button(name, () => send("/api/step", {name}));
  button("new game", () => send("/api/reset", {}));
  show(reply);
});
addEventListener("keydown", event => {
  const name = keys[event.key];
  if (actions.includes(name)) { event.preventDefault(); send("/api/step", {name}); }
});
</script></body></html>
"""


class PageServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows it would let two programs share a port

    def __init__(self, game: GameEnvironment, title: str, port: int) -> None:
        super().__init__((HOST, port), _Handler)
        self.game = game
        self.lock = Lock()
        self.moves: list[str] = []
        self.page = PAGE.replace("TITLE", html.escape(title)).encode()
        # A page on another site could otherwise reach this server through a name of its own.
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}

    def handle_error(self, request: object, client_address: object) -> None:
        """A browser drops a picture it no longer needs. That is not worth a traceback."""
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, client_address)  # type: ignore[arg-type]


class _Handler(BaseHTTPRequestHandler):
    server: PageServer
    timeout = 10

    def do_GET(self) -> None:
        path = self.path.partition("?")[0]
        if self.headers.get("Host") not in self.server.hosts:
            self._send(403, "text/plain", b"only this machine may play")
        elif path == "/":
            self._send(200, "text/html; charset=utf-8", self.server.page)
        elif path == "/api/state":
            self._send_state("")
        elif path == "/api/frame.png":
            try:
                with self.server.lock:
                    picture = self.server.game.render_png()
            except NotImplementedError:
                self._send(404, "text/plain", b"this game has no picture yet")
                return
            self._send(200, "image/png", picture)
        else:
            self._send(404, "text/plain", b"not found")

    def do_POST(self) -> None:
        # Read first, whatever the answer. Windows drops the answer if a body is still coming when we hang up.
        stated = self.headers.get("Content-Length", "")
        length = int(stated) if stated.isdecimal() else 0
        body = self.rfile.read(min(length, MAX_BODY))
        origin = self.headers.get("Origin")
        allowed = origin is None or origin.removeprefix("http://") in self.server.hosts
        if self.headers.get("Host") not in self.server.hosts or not allowed:
            self._send(403, "text/plain", b"only this machine may play")
            return
        if length > MAX_BODY:
            self._send(413, "text/plain", b"too long")
            return
        message = ""
        try:
            if self.path == "/api/reset":
                with self.server.lock:
                    self.server.game.reset()
                    self.server.moves.clear()
            elif self.path == "/api/step":
                action = Action.from_json(json.loads(body))
                with self.server.lock:
                    playing = self.server.game.status() is Status.PLAYING
                    message = self.server.game.step(action).message
                    if playing:
                        self.server.moves.append(action.name)
            else:
                self._send(404, "text/plain", b"not found")
                return
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            message = f"that did not work: {error}"
        self._send_state(message)

    def _send_state(self, message: str) -> None:
        with self.server.lock:
            game = self.server.game
            reply: JsonObject = {
                "state": game.state(),
                "status": game.status().value,
                "actions": list(game.action_names()),
                "message": message,
                "moves": self.server.moves,
            }
        self._send(200, "application/json", json.dumps(reply).encode())

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a line per move is noise."""


def read_moves(text: str, actions: tuple[str, ...]) -> list[str]:
    """Action names with commas between them, or letters such as `URR` in a game with the four directions."""
    names = [name.strip() for name in text.split(",") if name.strip()]
    letters = {name[0].upper(): name for name in ("up", "down", "left", "right") if name in actions}
    if len(names) == 1 and names[0] not in actions and set(names[0].upper()) <= set(letters):
        return [letters[letter] for letter in names[0].upper()]
    return names


def main(game: GameEnvironment, title: str, argv: list[str] | None = None) -> None:
    """The command line of a game's `play.py`."""
    parser = argparse.ArgumentParser(description=title)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--moves", help="play moves, such as URR or up,right,right, and print the state")
    args = parser.parse_args(argv)
    game.reset()
    if args.moves is not None:
        names = read_moves(args.moves, game.action_names())
        if unknown := sorted(set(names) - set(game.action_names())):
            known = ", ".join(game.action_names())
            parser.error(f"unknown action {unknown[0]!r}. Put commas between moves. The actions are: {known}")
        for name in names:
            game.step(Action(name))
        print(json.dumps({"state": game.state(), "status": game.status().value}))
        return
    try:
        server = PageServer(game, title, args.port)
    except OSError as error:
        sys.exit(f"cannot use port {args.port}: {error.strerror}. Try another with --port.")
    with server:
        print(f"{title} is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
