"""A browser page for any game that can draw itself: its picture, a button per action, and the arrow keys.

A game starts with this and can replace it later with a page of its own. Only this machine can connect.
"""

from __future__ import annotations

import argparse
import contextlib
import html
import importlib
import inspect
import json
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from core.first_look import last_change
from interfaces import Action, GameEnvironment, Status
from interfaces.serialization import JsonObject

HOST = "127.0.0.1"
MAX_BODY = 4096

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>TITLE</title>
<style>
:root { color-scheme: dark; --gold: #ffd23f }
body { box-sizing: border-box; min-height: 100vh; margin: 0; padding: clamp(16px, 3vh, 32px) 16px;
  color: #fbf8ef; font: 17px/1.5 "Avenir Next", "Segoe UI", system-ui, sans-serif; text-align: center;
  background: linear-gradient(transparent, #0b0d12 420px), #0b0d12
    repeating-conic-gradient(#3a7a3e2e 0 25%, transparent 0 50%) 0 0 / 128px 128px }
h1 { margin: 0 0 16px; font-size: clamp(30px, 6vw, 48px); line-height: 1; letter-spacing: -.03em }
:root { --tall: 62vh }
@media (max-height: 480px) { :root { --tall: 46vh } h1 { margin: 0 0 8px; font-size: 26px } }
img { display: block; margin: auto; border-radius: 10px }
.won img { box-shadow: 0 0 0 4px var(--gold), 0 0 60px #ffd23f66; transition: box-shadow .4s }
#status { min-height: 1.5em; margin: 12px 0; font-size: 20px }
.won #status, .lost #status { font-size: 28px; font-weight: 800 } .won #status { color: var(--gold) }
button { min-width: 56px; min-height: 48px; margin: 3px; padding: 8px 18px;
  border: 2px solid #fbf8ef; border-radius: 8px; background: #0b0d12; color: inherit; font: inherit;
  font-weight: 700; cursor: pointer; touch-action: manipulation }
button:hover, .won .again, .lost .again { border-color: var(--gold); background: var(--gold); color: #2b2005 }
:focus-visible { outline: 3px solid var(--gold); outline-offset: 3px }
pre { white-space: pre-wrap; overflow-wrap: anywhere; user-select: all }
details { max-width: 640px; margin: 16px auto 0; color: #b5b8c2; font-size: 15px } summary { cursor: pointer }
[hidden] { display: none }
</style></head><body>
<h1>TITLE</h1>
<img id="picture" alt="The game"><pre id="state" hidden></pre>
<p id="status" role="status"></p><div id="buttons"></div>
<details id="moves" hidden><summary></summary><pre></pre></details>
<script>
const keys = {ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right"};
const signs = {up: "\u2191", down: "\u2193", left: "\u2190", right: "\u2192"};
const picture = document.getElementById("picture");
let actions = [], shown = 0, waiting = 0;
// Without a picture the page shows the state in words, and why, unless the game just cannot draw itself yet.
function drawn(isDrawn) { picture.hidden = !isDrawn; document.getElementById("state").hidden = isDrawn; }
picture.onerror = async () => {
  drawn(false);
  const reply = await fetch("/api/frame.png");
  if (reply.status === 500) document.getElementById("status").textContent = await reply.text();
};
// Pixel art stays crisp when it grows. A larger picture is smooth already.
picture.onload = () => {
  drawn(true);
  const shape = picture.naturalWidth / picture.naturalHeight;
  picture.style.width = `min(100%, calc(var(--tall) * ${shape}), ${640 * shape}px)`;
  picture.style.imageRendering = picture.naturalWidth > 320 ? "auto" : "pixelated";
};
function show(reply) {
  const count = reply.moves.length, inMoves = `in ${count} ${count === 1 ? "move" : "moves"}`;
  const words = {won: `You won ${inMoves}!`, lost: `Lost ${inMoves}.`, playing: ""}[reply.status];
  document.body.className = reply.status;
  picture.src = "/api/frame.png?" + shown++;
  document.getElementById("state").textContent = JSON.stringify(reply.state);
  document.getElementById("status").textContent = [words, reply.message].filter(Boolean).join(" ");
  const moves = document.getElementById("moves");
  moves.hidden = !count;
  moves.querySelector("summary").textContent = "Your moves, for solution/actions.json";
  moves.querySelector("pre").textContent =
    JSON.stringify([{player: 0, tool: "act", arguments: {actions: reply.moves}}]);
}
// One after the other, so that fast fingers cannot change the order of the moves.
let last = Promise.resolve();
function queue(work) {
  waiting++;
  // Whatever goes wrong with one move, the next one still gets its turn.
  last = last.then(work).catch(() => {
    document.getElementById("status").textContent = "That did not work. The terminal may say why.";
  }).finally(() => waiting--);
}
queue(async () => {
  const reply = await (await fetch("/api/state")).json();
  actions = reply.actions;
  for (const name of actions) button(signs[name] || name, name, () => send("/api/step", {name}));
  button("New game", "new game", () => send("/api/reset", {})).className = "again";
  show(reply);
});
function send(path, body) {
  queue(async () => show(await (await fetch(path, {method: "POST", body: JSON.stringify(body)})).json()));
}
function button(label, name, act) {
  const b = document.createElement("button");
  b.textContent = label;
  b.setAttribute("aria-label", name);
  b.onclick = act;
  document.getElementById("buttons").append(b);
  return b;
}
addEventListener("keydown", event => {
  const name = keys[event.key];
  // Before the first answer nobody knows the actions, so such a key waits.
  if (!name || event.ctrlKey || event.metaKey || event.altKey) return;
  if (actions.length && !actions.includes(name)) return;
  event.preventDefault();
  // A held key must not pile up moves that go on after it is let go.
  if (event.repeat && waiting) return;
  if (actions.length) send("/api/step", {name});
  else queue(() => { if (actions.includes(name)) send("/api/step", {name}); });
});
</script></body></html>
"""


def _name(error: BaseException) -> str:
    return f"{type(error).__name__}: {error}"


class PageServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows it would let two programs share a port

    def __init__(self, game: GameEnvironment, title: str, port: int) -> None:
        super().__init__((HOST, port), _Handler)
        self.game = game
        self.notice = ""
        module = type(game).__module__
        # The folder that the game's package lies in: `my_game.env` is in my_game/env.py.
        self.folder = Path(inspect.getfile(type(game))).resolve().parents[module.count(".")]
        self.seen = last_change(self.folder)
        self.lock = Lock()
        self.moves: list[str] = []
        self.page = PAGE.replace("TITLE", html.escape(title)).encode()
        # A page on another site could otherwise reach this server through a name of its own.
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}

    def refresh(self) -> None:
        """Load the game again if its files have changed. If the new code is broken, the old game goes on."""
        now = last_change(self.folder)
        if now == self.seen:
            return
        self.seen, kind = now, type(self.game)
        if inspect.signature(kind).parameters:
            # Nobody here knows what this one was made with, such as a level.
            self.notice = "To see your last change, stop the game in the terminal and start it again."
            return
        mine = {
            name: module for name, module in list(sys.modules.items())
            if name != "__main__" and (file := getattr(module, "__file__", None))
            and Path(file).resolve().is_relative_to(self.folder)
        }  # fmt: skip
        for name in mine:
            del sys.modules[name]
        try:
            importlib.invalidate_caches()
            game: GameEnvironment = getattr(importlib.import_module(kind.__module__), kind.__name__)()
            game.reset()
            with contextlib.suppress(NotImplementedError):
                game.render_png()
        except (Exception, SystemExit) as error:  # noqa: BLE001 - a game that is still being written
            traceback.print_exc()
            sys.modules.update(mine)
            self.notice = f"Your last change does not work yet: {_name(error)}"
            return
        self.game, self.notice = game, ""
        self.moves.clear()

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
            with self.server.lock:
                self.server.refresh()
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
            except (Exception, SystemExit) as error:  # noqa: BLE001 - a game that is still being written
                traceback.print_exc()
                self._send(500, "text/plain; charset=utf-8", f"Drawing failed: {_name(error)}".encode())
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
                    self.server.refresh()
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
        except (Exception, SystemExit) as error:  # noqa: BLE001 - a game that is still being written
            traceback.print_exc()
            message = f"that did not work: {_name(error)}"
        self._send_state(message)

    def _send_state(self, message: str) -> None:
        with self.server.lock:
            game = self.server.game
            reply: JsonObject = {
                "state": game.state(),
                "status": game.status().value,
                "actions": list(game.action_names()),
                "message": " ".join(filter(None, (message, self.server.notice))),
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
