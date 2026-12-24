"""Installs the built wheel as a stranger would, outside this repository, and uses it.

    uv build playtester --out-dir dist
    python .github/try_playtester_wheel.py dist

It needs uv and Python 3.11 or later, and nothing of this repository. Each way of installing gets a new
folder and environment, and must not find this repository's files. With --git it installs from an address too.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

COMMANDS = ("init", "doctor", "play", "run", "report", "mcp", "conformance")
LONGEST_SEC = 600


def call(*command: str | Path, folder: Path, code: int = 0) -> str:
    """Runs a command, and stops everything if its exit code is another one."""
    words = [str(word) for word in command]
    kept = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV", "UV_PROJECT")}
    env = {**kept, "PYTHONUTF8": "0"}
    done = subprocess.run(
        words, cwd=folder, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=LONGEST_SEC
    )
    said = (done.stdout + done.stderr).decode(errors="replace")
    if done.returncode != code:
        sys.exit(f"{' '.join(words)}\ngave {done.returncode} instead of {code}:\n{said}")
    return said


def program(environment: Path, name: str) -> Path:
    return environment / ("Scripts" if os.name == "nt" else "bin") / name


def use(playtester: list[str | Path], folder: Path) -> None:
    """The first steps in a game that has no engine, with a name that old programs trip over."""
    game = folder / "Mond Gärten"
    game.mkdir()
    print("   ", call(*playtester, "--version", folder=game).strip())
    listing = call(*playtester, folder=game)
    for command in COMMANDS:
        if f"\n    {command} " not in listing:
            sys.exit(f"`{command}` is not in the list of commands:\n{listing}")
        call(*playtester, command, "--help", folder=game)
    (game / "index.html").write_text("<title>Moon</title>", encoding="utf-8")
    screen = ("init", "--screen", "index.html")
    call(*playtester, *screen, folder=game, code=1)  # Nobody said yes.
    if (game / "playtester.toml").exists():
        sys.exit("`init` wrote without a yes")
    call(*playtester, *screen, "--yes", folder=game)
    call(*playtester, *screen, "--yes", folder=game)
    call(*playtester, "doctor", "--no-start", folder=folder, code=1)  # Nothing is set up there.


def with_pip(source: str, folder: Path) -> None:
    call(sys.executable, "-m", "venv", folder / "venv", folder=folder)
    python = program(folder / "venv", "python")
    call(python, "-m", "pip", "install", "--quiet", source, folder=folder)
    use([program(folder / "venv", "playtester")], folder)
    where = call(python, "-c", "import playtester; print(playtester.__file__)", folder=folder)
    if "site-packages" not in where:
        sys.exit(f"this is not the installed one: {where}")


def with_uv(source: str, folder: Path) -> None:
    call("uv", "init", "--quiet", "--bare", "--python", sys.executable, folder=folder)
    call("uv", "add", "--quiet", source, folder=folder)
    use(["uv", "run", "--project", folder, "playtester"], folder)


def with_uvx(source: str, folder: Path) -> None:
    use(["uvx", "--python", sys.executable, "--from", source, "playtester"], folder)


WAYS = {"pip": with_pip, "uv": with_uv, "uvx": with_uvx}


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("dist", type=Path, help="the folder with one wheel")
    parser.add_argument("--git", help="git+https://github.com/a/b@main#subdirectory=playtester")
    parser.add_argument("--extra", action="append", default=[], help="also install this extra, with pip")
    args = parser.parse_args()
    (wheel,) = args.dist.resolve().glob("*.whl")
    sources = [str(wheel), *([f"playtester @ {args.git}"] if args.git else [])]
    for source in sources:
        for name, way in WAYS.items():
            print(f"{name}: {source}")
            folder = Path(tempfile.mkdtemp(prefix="playtester-"))
            way(source, folder)
            shutil.rmtree(folder, ignore_errors=True)
    for extra in args.extra:
        print(f"pip with [{extra}]")
        folder = Path(tempfile.mkdtemp(prefix="playtester-"))
        with_pip(f"playtester[{extra}] @ {wheel.as_uri()}", folder)
        shutil.rmtree(folder, ignore_errors=True)
    print("ok")


if __name__ == "__main__":
    main()
