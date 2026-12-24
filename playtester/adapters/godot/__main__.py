"""Starts a Godot project for a playtest: `python -m playtester.adapters.godot <folder>`.

It builds and imports what changed, finds a screen, and gives the game a home of its own, so that every
playtest is that of a new player and the maker's saved games stay as they are. What it prints goes into the
tester's log.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from playtester.adapters.godot import engine
from playtester.errors import PlaytesterError

FPS = 60
STAMP = ".godot/playtester.stamp"
NOT_ASSETS = {".godot", ".git", ".playtester", ".import", ".mono", "bin", "obj"}


def say(text: str) -> None:
    print(f"playtester: {text}", flush=True)


def _newest(root: Path) -> float:
    newest = 0.0
    for folder, names, files in os.walk(root):
        names[:] = [name for name in names if name not in NOT_ASSETS]
        for file in files:
            with contextlib.suppress(OSError):
                newest = max(newest, os.stat(os.path.join(folder, file)).st_mtime)
    return newest


def prepare(program: engine.Program, root: Path) -> None:
    """What the editor does when it opens a project. Without it, pictures and new classes are missing."""
    stamp = root / STAMP
    if stamp.is_file() and stamp.stat().st_mtime > _newest(root):
        return
    started = time.monotonic()
    if program.number >= (4, 3):
        arguments = ["--headless", "--path", str(root), "--import"]
    else:
        arguments = ["--headless", "--path", str(root), "--editor", "--quit"]
    say("importing the project. The first time can take minutes")
    if engine.uses_csharp(root):
        _build(program, root)
    done = subprocess.run(
        [program.path, *arguments],
        check=False,
        env=_without_tester(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    # Hundreds of lines of progress would hide what matters.
    for line in done.stdout.splitlines():
        if re.match(r"\s*(SCRIPT |USER )?ERROR|\s+at: ", line):
            print(line, flush=True)
    if done.returncode != 0:
        say(f"the import ended with code {done.returncode}. Trying to play all the same")
    stamp.parent.mkdir(exist_ok=True)
    stamp.touch()
    say(f"imported in {time.monotonic() - started:.0f} s")


def _build(program: engine.Program, root: Path) -> None:
    if not any(root.glob("*.csproj")):
        return
    command = [program.path, "--headless", "--path", str(root), "--build-solutions", "--quit"]
    if shutil.which("dotnet"):
        command = ["dotnet", "build", str(next(root.glob("*.csproj"))), "-nologo", "-v", "quiet"]
    if subprocess.run(command, check=False, env=_without_tester()).returncode != 0:
        raise engine.GodotError("the C# code of the game does not build", "correct the errors above")


def _without_tester() -> dict[str, str]:
    """The editor must not think that it is being played."""
    return {name: value for name, value in os.environ.items() if not name.startswith("PLAYTESTER_")}


@contextlib.contextmanager
def _screen(*, show: bool) -> Iterator[tuple[list[str], dict[str, str]]]:
    """Arguments and environment. On Linux the game gets a screen of its own, so it takes nobody's mouse."""
    if sys.platform != "linux" or (show and engine.has_display()):
        yield [], {}
        return
    if not engine.has_xvfb():
        if engine.has_display():
            yield [], {}
            return
        say("no screen and no Xvfb, so there are no pictures. fix: sudo apt install xvfb")
        yield ["--headless"], {}
        return
    read, write = os.pipe()
    # -terminate: it ends with the game, also if nobody is left to end it.
    server = subprocess.Popen(
        ["Xvfb", "-displayfd", str(write), "-screen", "0", "2560x1440x24", "-nolisten", "tcp", "-terminate"],
        pass_fds=[write],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.close(write)
    try:
        with os.fdopen(read) as numbers:
            number = numbers.readline().strip()
        if not number:
            raise engine.GodotError("Xvfb did not start", "run `Xvfb :99` to see why")
        # Nobody has a graphics card behind Xvfb. OpenGL in software is what works everywhere.
        renderer = ["--rendering-method", "gl_compatibility", "--windowed"]
        yield renderer, {"DISPLAY": f":{number}", "WAYLAND_DISPLAY": "", "LIBGL_ALWAYS_SOFTWARE": "1"}
    finally:
        server.terminate()
        server.wait()


def _play(program: engine.Program, root: Path, extra: list[str]) -> int:
    show = os.environ.get("PLAYTESTER_SHOW", "") not in ("", "0")
    with tempfile.TemporaryDirectory(prefix="playtester-", ignore_cleanup_errors=True) as home:
        environment = dict(os.environ, PLAYTESTER_FIXED_FPS=str(FPS))
        if not os.environ.get("PLAYTESTER_KEEP_SAVES"):
            # Where Godot puts user://, on Linux and macOS, and on Windows.
            environment |= {"XDG_DATA_HOME": home, "APPDATA": home}
        with _screen(show=show) as (arguments, more):
            command = [program.path, "--path", str(root), "--fixed-fps", str(FPS), "--audio-driver", "Dummy"]
            game = subprocess.Popen([*command, *arguments, *extra], env=environment | more)
            if threading.current_thread() is threading.main_thread():
                signal.signal(signal.SIGTERM, lambda *_: game.terminate())
            try:
                return game.wait()
            finally:
                if game.poll() is None:
                    game.kill()
                    game.wait()


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m playtester.adapters.godot", description=__doc__)
    parser.add_argument("folder", type=Path, help="the folder with project.godot")
    parser.add_argument("--godot", help="the program, instead of the one that is found")
    parser.add_argument("--prepare", action="store_true", help="only build and import")
    args, extra = parser.parse_known_args()
    root = args.folder.resolve()
    if args.godot:
        os.environ["GODOT"] = args.godot
    try:
        program = engine.find(root)
        say(f"Godot {program.version} at {program.path}")
        prepare(program, root)
        return 0 if args.prepare else _play(program, root, extra)
    except PlaytesterError as error:
        print(f"playtester: {error.message}\n  fix: {error.fix}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
