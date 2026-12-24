"""`train <game>`: a game's own bot learns on this machine, and a page shows it.

A game with such a trainer names it in its `environment.toml`:

    [train]
    script = "../reference_bot/train_whole.py"  # writes into --out, and goes on when it is started again
    page = "web/train_page.py"                 # optional: `page.py FOLDER --port N` serves a page

    [train.parts]                              # optional: what `--only NAME` trains instead
    fight = "../reference_bot/train_live.py"

A task whose agent has to train something names its trainer in the same way, in `training/train.toml`.

All are programs of their own, so Ctrl+C reaches them as it does in the terminal. An agent that
runs this in the background stops it with a signal to this process alone, which then ends both.
"""

from __future__ import annotations

import argparse
import contextlib
import signal
import subprocess
import sys
import threading
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from core import play, tasks
from core.errors import UsageError, suggest


@dataclass(frozen=True, slots=True)
class Course:
    script: Path
    page: Path | None
    parts: dict[str, Path]


def trainers() -> dict[str, Course]:
    """Every game and every task that has a trainer, by folder name."""
    found: dict[str, Course] = {}
    games = tasks.ENVIRONMENTS.glob("*/*/*/environment/environment.toml")
    for file in sorted([*games, *tasks.ENVIRONMENTS.glob("*/*/*/derived_tasks/*/training/train.toml")]):
        table = tomllib.loads(file.read_text(encoding="utf-8")).get("train")
        if table:
            home = file.parent
            page = (home / str(table["page"])).resolve() if "page" in table else None
            parts = {name: (home / str(path)).resolve() for name, path in table.get("parts", {}).items()}
            found[home.parent.name] = Course((home / str(table["script"])).resolve(), page, parts)
    return found


@contextlib.contextmanager
def _hearing_every_stop() -> Iterator[None]:
    """A shell script starts background programs deaf to Ctrl+C, and `kill` alone would leave the page."""

    def stop(*_: object) -> None:
        raise KeyboardInterrupt

    if threading.current_thread() is not threading.main_thread():
        yield
        return
    before = {s: signal.signal(s, stop) for s in (signal.SIGINT, signal.SIGTERM)}
    try:
        yield
    finally:  # or processes that are forked later would not end when they are told to
        for number, handler in before.items():
            signal.signal(number, handler)


def _wait(process: subprocess.Popen[bytes]) -> tuple[int, bool]:
    """Its exit code, and whether a stop came. The process gets time to end well."""
    try:
        return process.wait(), False
    except KeyboardInterrupt:
        try:
            try:
                return process.wait(timeout=3), True
            except subprocess.TimeoutExpired:  # only this process was told
                if sys.platform != "win32":
                    process.send_signal(signal.SIGINT)
                return process.wait(timeout=60), True
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            process.kill()
            return process.wait(), True


def cmd_train(args: argparse.Namespace) -> bool:
    found = trainers()
    if args.game not in found:
        raise UsageError(f"no bot can be trained for {args.game!r}. {suggest(args.game, list(found))}")
    course = found[args.game]
    script, page = course.script, course.page
    if args.only is not None:
        if args.only not in course.parts:
            raise UsageError(
                f"{args.game} has no part {args.only!r}. {suggest(args.only, list(course.parts))}"
            )
        script = course.parts[args.only]
    name = "-".join([args.game, "training", *([args.only] if args.only else []), *["quick"] * args.quick])
    folder = (args.out or tasks.REPO / "runs" / name).resolve()
    options = ["--out", str(folder), "--seed", str(args.seed)]
    options += ["--rounds", str(args.rounds)] if args.rounds is not None else []
    options += [f"--{word}" for word in ("quick", "new") if getattr(args, word)]
    with _hearing_every_stop():
        shown = None
        if page is not None and not args.no_page:
            port = args.port or play.free_port()
            if play.listening(port):
                raise UsageError(f"port {port} is already in use. Try another with --port, or leave it out")
            shown = subprocess.Popen([sys.executable, str(page), str(folder), "--port", str(port)])
            print(f"Watch it learn: http://{play.HOST}:{port}/", flush=True)
            if not args.no_open:
                threading.Thread(target=play._open_when_ready, args=(port,), daemon=True).start()
        try:
            code, stopped = _wait(subprocess.Popen([sys.executable, str(script), *options]))
            if shown is not None and code == 0 and not stopped:
                print("The page stays open until you press Ctrl+C.", flush=True)
                _wait(shown)
        finally:
            if shown is not None and shown.poll() is None:
                shown.terminate()
                shown.wait()
    return code == 0


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    train = commands.add_parser(
        "train", help="watch a bot or a worm learn on this machine; needs no Docker, key or account"
    )
    train.add_argument("game", help="for example deeproot, or teach_a_worm")
    train.add_argument("--only", metavar="PART", help="train one part of the bot, for example fight")
    train.add_argument("--rounds", type=int, help="how many in all; more than before trains further")
    train.add_argument("--quick", action="store_true", help="one tiny round, to see that it works")
    train.add_argument("--new", action="store_true", help="start again, and keep the earlier training")
    train.add_argument("--seed", type=int, default=0, help="another number gives another training")
    train.add_argument("--out", type=Path, metavar="FOLDER", help="default: runs/<game>-training")
    train.add_argument("--no-page", action="store_true", help="print the rounds only")
    train.add_argument("--no-open", action="store_true", help="serve the page without opening a browser")
    train.add_argument("--port", type=int, help=f"default: {play.PORT}, or a free port if that is taken")
    train.set_defaults(run=cmd_train)
