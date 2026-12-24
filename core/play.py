"""Start a game in the browser, or play it from the terminal with `--moves`."""

from __future__ import annotations

import argparse
import runpy
import socket
import sys
import threading
import time
import tomllib
import webbrowser
from pathlib import Path

from core import tasks
from core.errors import UsageError, suggest

FIRST_GAME = "carrot_count_sheep_level_1"
HOST = "127.0.0.1"
PORT = 8000
START_SEC = 30


def games() -> dict[str, Path]:
    """Every game that ships an `environment/play.py`, by folder name.

    A `page/play.py` beside `environment/` comes first. There a page can change without changing any task.
    A task with rules of its own can be played too, if it has a `watch/play.py`.
    """
    found: dict[str, Path] = {}
    for folder in ("derived_tasks/*/watch", "environment", "page"):
        found |= {p.parent.parent.name: p for p in sorted(tasks.ENVIRONMENTS.glob(f"*/*/*/{folder}/play.py"))}
    return found


def _controls(script: Path) -> set[str]:
    game = script.parents[3] if script.parent.name == "watch" else script.parent.parent
    file = game / "environment" / "environment.toml"
    settings = tomllib.loads(file.read_text(encoding="utf-8"))
    return set(settings.get("controls", ()))


def _has_page(script: Path) -> bool:
    return bool({"keyboard", "mouse"} & _controls(script))


def _by_hand(script: Path) -> bool:
    """`controls` names the keyboard or mouse if a game has a page, and the terminal if it is played there."""
    return _has_page(script) or "terminal" in _controls(script)


def find_game(name: str) -> Path:
    found = games()
    if name in found and not _by_hand(found[name]):
        readme = (found[name].parent / "README.md").relative_to(tasks.ENVIRONMENTS.parent).as_posix()
        raise UsageError(f"{name} cannot be played by hand yet. See {readme} for what it can do.")
    found = {n: p for n, p in found.items() if _by_hand(p)}
    if name not in found:
        raise UsageError(f"there is no game called {name!r}. {suggest(name, list(found))}")
    return found[name]


def listening(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex((HOST, port)) == 0


def free_port() -> int:
    """The usual port, or any free one when something already uses it."""
    if not listening(PORT):
        return PORT
    with socket.socket() as probe:
        probe.bind((HOST, 0))
        return int(probe.getsockname()[1])


def _open_when_ready(port: int) -> None:
    deadline = time.monotonic() + START_SEC
    while time.monotonic() < deadline:
        if listening(port):
            webbrowser.open(f"http://{HOST}:{port}/")
            return
        time.sleep(0.1)


def cmd_play(args: argparse.Namespace) -> bool:
    script = find_game(args.game)
    if args.moves is not None:
        options = ["--moves", args.moves]
    elif not _has_page(script):
        options = []
    else:
        if args.port and listening(args.port):
            # On Windows two programs can hold one port, so the game itself would not notice.
            raise UsageError(f"port {args.port} is already in use. Try another with --port, or leave it out")
        port = args.port or free_port()
        options = ["--port", str(port)]
        if not args.no_open:
            threading.Thread(target=_open_when_ready, args=(port,), daemon=True).start()
    sys.argv = [str(script), *options]
    runpy.run_path(str(script), run_name="__main__")
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    play = commands.add_parser("play", help="play a game yourself; needs no Docker, key or account")
    play.add_argument("game", nargs="?", default=FIRST_GAME, help=f"default: {FIRST_GAME}")
    play.add_argument("--moves", help="make these moves, print the state as JSON and stop")
    play.add_argument("--port", type=int, help=f"default: {PORT}, or a free port if that is taken")
    play.add_argument("--no-open", action="store_true", help="do not open a browser")
    play.set_defaults(run=cmd_play)
