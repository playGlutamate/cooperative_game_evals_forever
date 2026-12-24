"""Lets `playtester` play a program or a web page that nobody changed.

`python3 -m playtester.screen --command ./game` is an adapter like the one inside a Unity or a Godot game: it
connects to PLAYTESTER_ADDRESS and speaks playtester/1 (PROTOCOL.md). It needs only the standard library, so
that it also runs in a container that holds nothing but Python.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import signal
import socket
import sys
import threading
from pathlib import Path
from typing import Any

from .body import Body, CannotStart, Ended
from .browser import Page
from .game import ScreenGame
from .program import Program

Json = dict[str, Any]

LONGEST_SIDE = 1280
_BUSY_EVERY = 10.0
_ABOUT = (
    "You see the game as a picture and play it with keys and mouse, like a person at a screen. The game "
    "stands still while you think. Time passes only during your actions. There is no sound."
)
_ABOUT_RUNNING = (
    "You see the game as a picture and play it with keys and mouse. It goes on while you think. "
    "There is no sound."
)


def _size(text: str) -> tuple[int, int]:
    width, _, height = text.lower().partition("x")
    if not (width.isdigit() and height.isdigit()):
        raise argparse.ArgumentTypeError("must look like 1280x720")
    size = int(width), int(height)
    if min(size) < 64 or max(size) > LONGEST_SIDE:
        raise argparse.ArgumentTypeError(f"must be from 64 to {LONGEST_SIDE} on each side")
    return size


def _speed(text: str) -> float | None:
    if text == "auto":
        return None
    try:
        speed = float(text)
    except ValueError:
        speed = 0.0
    if not 0.05 <= speed <= 1:
        raise argparse.ArgumentTypeError("must be auto, or a number from 0.05 to 1")
    return speed


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python3 -m playtester.screen", description=__doc__)
    parser.add_argument("--command", help="the program to start; with --url, the server of that page")
    parser.add_argument(
        "--command-json", type=json.loads, help="the same as a JSON list, so that nothing needs quotes"
    )
    parser.add_argument("--url", help="a web address, an HTML file, or a folder with an index.html")
    parser.add_argument("--folder", type=Path, default=Path(), help="where the program is started")
    parser.add_argument("--name", help="what the game is called")
    parser.add_argument("--about", default="", help="what a player should know before the first move")
    parser.add_argument("--size", type=_size, default=(1280, 720), help="of the screen, such as 1280x720")
    parser.add_argument(
        "--time", choices=("stopped", "running"), default="stopped", help="between two actions"
    )
    parser.add_argument("--speed", type=_speed, default=None, help="of the game's clock: auto, or 0.05 to 1")
    parser.add_argument("--settle", type=float, default=1.0, help="most seconds to wait for a still picture")
    parser.add_argument("--picture", choices=("jpeg", "png"), default="jpeg")
    parser.add_argument(
        "--start-seconds", type=float, default=110, help="how long the game may take to show something"
    )
    return parser


def _body(args: argparse.Namespace) -> Body:
    command = args.command_json or shlex.split(args.command or "")
    stops, folder = args.time == "stopped", args.folder.resolve()
    if args.url:
        return Page(
            args.url,
            server=command,
            folder=folder,
            size=args.size,
            stops=stops,
            start_seconds=args.start_seconds,
        )
    if not sys.platform.startswith("linux"):
        raise CannotStart(
            "A program can only be played unchanged on Linux. Here, use `playtester run --container` with a "
            "Linux build, a web build with `url`, or the adapter for your engine."
        )
    return Program(
        command,
        folder=folder,
        size=args.size,
        stops=stops,
        speed=args.speed,
        start_seconds=args.start_seconds,
    )


class Line:
    """The connection to the tester. While an answer takes long, it says now and then that work goes on."""

    def __init__(self, address: str) -> None:
        host, _, port = address.rpartition(":")
        self._socket = socket.create_connection((host, int(port)), timeout=10)
        self._socket.settimeout(None)
        self._reader = self._socket.makefile("rb")
        self._lock = threading.Lock()

    def send(self, message: Json) -> None:
        data = json.dumps(message, ensure_ascii=False).encode() + b"\n"
        with self._lock:
            self._socket.sendall(data)

    def receive(self) -> Json | None:
        while True:
            line = self._reader.readline()
            if not line:
                return None
            if line.strip():
                message = json.loads(line)
                if isinstance(message, dict):
                    return message

    def busy(self, ident: object, done: threading.Event) -> None:
        while not done.wait(_BUSY_EVERY):
            try:
                self.send({"id": ident, "busy": True})
            except OSError:
                return


def _serve(line: Line, game: ScreenGame) -> int:
    while (request := line.receive()) is not None:
        ident = request.get("id")
        if request.get("op") == "refused":
            print(f"playtester refused this game: {request.get('error')}", file=sys.stderr)
            return 1
        if request.get("op") == "quit":
            line.send({"id": ident, "ok": True})
            return 0
        done = threading.Event()
        helper = threading.Thread(target=line.busy, args=(ident, done), daemon=True)
        helper.start()
        try:
            answer = game.answer(request)
        finally:
            done.set()
            helper.join()
        line.send({"id": ident, **answer})
    return 0


def _exit_code(end: Ended) -> int:
    """As a shell gives it: the tester shows it as the exit code of the game."""
    code = 1 if end.code is None else end.code
    return 128 - code if code < 0 else code


def _stop(_number: int, _frame: object) -> None:
    raise SystemExit(0)


def main(arguments: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(arguments)
    if not (args.url or args.command or args.command_json):
        parser.error("give --command or --url")
    address = os.environ.get("PLAYTESTER_ADDRESS")
    if not address:
        parser.error(
            "PLAYTESTER_ADDRESS is not set. `playtester play` and `playtester run` start this for you."
        )
    signal.signal(signal.SIGTERM, _stop)
    body: Body | None = None
    try:
        body = _body(args)
        game = ScreenGame(body, size=args.size, settle=args.settle, picture=args.picture)
        line = Line(address)
        game.start()
        stopped = args.time == "stopped"
        line.send(
            {
                "op": "hello",
                "protocol": "playtester/1",
                "token": os.environ.get("PLAYTESTER_TOKEN", ""),
                "game": args.name or game.about.get("name") or _title(body) or _guess_name(args),
                "engine": body.engine,
                "about": "\n\n".join(
                    filter(
                        None, [args.about or game.about.get("about"), _ABOUT if stopped else _ABOUT_RUNNING]
                    )
                ),
                "actions": game.actions(),
                "can": ["reset", "screenshot", "state", "frames"],
                "real_time": not stopped,
            }
        )
        return _serve(line, game)
    except CannotStart as error:
        print(f"playtester: {error}", file=sys.stderr)
        return 1
    except Ended as end:
        print(f"playtester: {end}", file=sys.stderr)
        return _exit_code(end)
    except (ConnectionError, TimeoutError) as error:
        print(f"playtester: the connection to the tester is gone: {error}", file=sys.stderr)
        return 1
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)  # Nothing may stop the cleaning up.
        if body is not None:
            body.close()


def _title(body: Body) -> str:
    return body.title() if isinstance(body, Page) else ""


def _guess_name(args: argparse.Namespace) -> str:
    if args.url:
        return str(args.url)
    command = args.command_json or shlex.split(args.command)
    return Path(command[0]).name


if __name__ == "__main__":
    sys.exit(main())
