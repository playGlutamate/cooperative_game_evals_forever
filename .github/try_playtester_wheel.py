"""Installs the built wheel as a stranger would, outside this repository, and uses it.

    uv build playtester --out-dir dist
    python .github/try_playtester_wheel.py dist

It needs uv and Python 3.11 or later, and nothing of this repository. Each way of installing gets a new
folder and environment, and must not find this repository's files. With --git it installs from an address too.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NoReturn

COMMANDS = ("init", "doctor", "play", "run", "schedule", "report", "mcp", "conformance")
NAME = "cooperative-game-evals-forever"
LONGEST_SEC = 600
AT_ONCE = 3


class Failed(Exception):
    pass


def fail(why: str) -> NoReturn:
    raise Failed(why)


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
        fail(f"{' '.join(words)}\ngave {done.returncode} instead of {code}:\n{said}")
    return said


def program(environment: Path, name: str) -> Path:
    return environment / ("Scripts" if os.name == "nt" else "bin") / name


def use(playtester: list[str | Path], folder: Path) -> None:
    """The first steps in a game that has no engine, with a name that old programs trip over."""
    game = folder / "Mond Gärten"
    game.mkdir()
    call(*playtester, "--version", folder=game)
    listing = call(*playtester, folder=game)
    for command in COMMANDS:
        if f"\n    {command}" not in listing:
            fail(f"`{command}` is not in the list of commands:\n{listing}")
        call(*playtester, command, "--help", folder=game)
    (game / "index.html").write_text("<title>Moon</title>", encoding="utf-8")
    screen = ("init", "--screen", "index.html")
    call(*playtester, *screen, folder=game, code=1)  # Nobody said yes.
    if (game / "playtester.toml").exists():
        fail("`init` wrote without a yes")
    call(*playtester, *screen, "--yes", folder=game)
    call(*playtester, *screen, "--yes", folder=game)
    plain = folder / "plain"
    plain.mkdir()
    call(*playtester, "doctor", folder=plain, code=1)  # Nothing is set up there.
    (plain / "cave.py").write_text("from playtester.examples.lantern import Lantern\n", encoding="utf-8")
    call(*playtester, "init", "--yes", folder=plain)
    settings = plain / "playtester.toml"
    text = settings.read_text(encoding="utf-8").replace("playtester_game:PlaytesterGame", "cave:Lantern")
    settings.write_text(text, encoding="utf-8")
    said = call(*playtester, "doctor", folder=plain)
    if not said.startswith("ready"):
        fail(f"`doctor` does not say ready:\n{said}")
    # A whole playtest, without a model: the random player costs nothing.
    call(*playtester, "run", "--agent", "random", "--max-actions", "20", "--out", "report", folder=plain)
    for name in ("report.md", "report.html", "report.json"):
        if not (plain / "report" / name).is_file():
            fail(f"`run` wrote no {name}")
    plan = '[[playtest]]\ngame = "."\nagents = "random"\nruns = 2\nmax_actions = 5\n'
    (plain / "plan.toml").write_text(plan, encoding="utf-8")
    said = call(*playtester, "schedule", "plan.toml", folder=plain)
    if "2 playtests: 2 made, 0 with a crash, 0 failed." not in said:
        fail(f"`schedule` did not play twice:\n{said}")


def with_pip(source: str, folder: Path) -> None:
    call(sys.executable, "-m", "venv", folder / "venv", folder=folder)
    python = program(folder / "venv", "python")
    call(python, "-m", "pip", "install", "--quiet", source, folder=folder)
    use([program(folder / "venv", "playtester")], folder)
    where = call(python, "-c", "import playtester; print(playtester.__file__)", folder=folder)
    if "site-packages" not in where:
        fail(f"this is not the installed one: {where}")


def with_uv(source: str, folder: Path) -> None:
    call("uv", "init", "--quiet", "--bare", "--name", "stranger", "--python", sys.executable, folder=folder)
    call("uv", "add", "--quiet", source, folder=folder)
    use(["uv", "run", "--project", folder, "playtester"], folder)


def with_uvx(source: str, folder: Path) -> None:
    use(["uvx", "--python", sys.executable, "--from", source, "playtester"], folder)


WAYS = {"pip": with_pip, "uv": with_uv, "uvx": with_uvx}


def attempt(name: str, source: str) -> bool:
    folder = Path(tempfile.mkdtemp(prefix="playtester-"))
    try:
        WAYS[name](source, folder)
    except (Failed, subprocess.TimeoutExpired) as error:
        print(f"FAILED {name}: {source}\n{error}", flush=True)
        return False
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    print(f"ok     {name}: {source}", flush=True)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("dist", type=Path, help="the folder with one wheel")
    parser.add_argument("--git", help="git+https://github.com/a/b@main#subdirectory=playtester")
    parser.add_argument("--extra", action="append", default=[], help="also install this extra, with pip")
    args = parser.parse_args()
    (wheel,) = args.dist.resolve().glob("*.whl")
    sources = [str(wheel), *([f"{NAME} @ {args.git}"] if args.git else [])]
    jobs = [(name, source) for source in sources for name in WAYS]
    jobs += [("pip", f"{NAME}[{extra}] @ {wheel.as_uri()}") for extra in args.extra]
    with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
        results = list(pool.map(lambda job: attempt(*job), jobs))
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
