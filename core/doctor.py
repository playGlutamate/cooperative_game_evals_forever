"""Says what this machine can already do, what is missing and the exact command that fixes it."""

from __future__ import annotations

import argparse
import http.client
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tomllib
import urllib.error
from collections.abc import Callable, Collection
from dataclasses import dataclass, replace
from importlib import metadata
from pathlib import Path
from typing import Literal, get_args

from core import tasks
from core.containers import docker
from core.errors import InfraError
from core.models import OPENAI_HARNESS, openai_url
from core.probes import UnavailableError, load_environment
from interfaces import CLAUDE_HARNESS
from interfaces.serialization import JsonObject
from playtester.agents.openai import Server
from playtester.errors import PlaytesterError

type Goal = Literal["play", "check", "run"]
GOALS: tuple[Goal, ...] = get_args(Goal.__value__)

CLI = "uv run python -m core.cli"
TITLES: dict[Goal, str] = {
    "play": "Play and watch games",
    "check": "Test tasks",
    "run": "Have a model attempt a task",
}
NEXT: dict[Goal, str] = {
    "play": f"{CLI} replay",
    "check": f"{CLI} check basic_play_test",
    "run": f"{CLI} run basic_play_test --model <model>",
}
WAIT_SEC = 20
# The most letters that a path may have on Windows, and what the longest file in this repository has.
WINDOWS_LONGEST_PATH, LONGEST_FILE = 259, 220


@dataclass(frozen=True, slots=True)
class Need:
    """One thing a goal depends on. An optional one is reported, but does not hold the goal back."""

    name: str
    ok: bool
    detail: str = ""
    fix: str = ""
    optional: bool = False

    def lines(self) -> list[str]:
        mark = "ok     " if self.ok else "skipped" if self.optional else "MISSING"
        first = f"  {mark} {self.name}" + (f": {self.detail}" if self.detail else "")
        return [first] if self.ok or not self.fix else [first, f"          fix: {self.fix}"]


def _python() -> Need:
    found = ".".join(map(str, sys.version_info[:3]))
    return Need("Python 3.12 or newer", sys.version_info >= (3, 12), found, "uv python install 3.12")


def _short_path(root: Path = tasks.REPO, platform: str = sys.platform) -> list[Need]:
    """Windows refuses long paths unless it is told otherwise, and Git and Python then miss some files."""
    room = WINDOWS_LONGEST_PATH - LONGEST_FILE - 1
    if platform != "win32" or len(str(root)) <= room:
        return []
    fix = f"move this folder to a path of at most {room} letters, such as C:\\src\\evals"
    detail = "some recorded attempts may not open"
    return [Need("Short path", ok=False, detail=detail, fix=fix, optional=True)]


def _package(name: str, module: str) -> Need:
    if importlib.util.find_spec(module) is None:
        return Need(name, ok=False, fix="uv sync --all-extras    (about 160 MB)")
    return Need(name, ok=True, detail=metadata.version(name))


def _unset_game(name: str, file: Path, problem: str) -> Need:
    """`setup` in environment.toml names the script that makes a game ready, relative to its folder."""
    settings = tomllib.loads(file.read_text(encoding="utf-8"))
    if "setup" not in settings:
        return Need(name, ok=False, detail=problem, optional=True)
    script = (file.parent / str(settings["setup"])).relative_to(tasks.ENVIRONMENTS.parent).as_posix()
    if sys.platform == "win32" and script.endswith(".sh"):
        return Need(name, ok=False, detail="its setup needs Linux, macOS or WSL", optional=True)
    needs = f"    (needs {settings['setup_needs']})" if "setup_needs" in settings else ""
    return Need(name, ok=False, detail="needs a one-time setup", fix=script + needs, optional=True)


BROKEN = "Its code does not load"


def game_needs() -> list[Need]:
    """One for each game, called `game <folder>`: whether it runs here, or the command that makes it run."""
    needs: list[Need] = []
    for file in sorted(tasks.ENVIRONMENTS.glob("*/*/*/environment/environment.toml")):
        name = f"game {file.parent.parent.name}"
        try:
            load_environment(file.parent)
        except UnavailableError as error:
            needs.append(_unset_game(name, file, str(error)))
        except (Exception, SystemExit) as error:  # noqa: BLE001 - one unfinished game must not stop the others
            detail = f"{BROKEN}: {type(error).__name__}: {error}"
            needs.append(Need(name, ok=False, detail=detail, optional=True))
        else:
            needs.append(Need(name, ok=True))
    return needs


def docker_fix(error: str, platform: str = sys.platform) -> str:
    """The command that gets Docker going, judged from what Docker itself said."""
    if "permission denied" in error.lower():
        return "sudo usermod -aG docker $USER    then log out and in again"
    match platform:
        case "darwin":
            return "open -a Docker    then wait until it says it is running"
        case "win32":
            return "start Docker Desktop, then wait until it says it is running"
        case _:
            return "sudo systemctl start docker    (without systemd: sudo dockerd &)"


def _docker() -> Need:
    if shutil.which("docker") is None:
        return Need("Docker", ok=False, detail="not installed", fix="https://docs.docker.com/get-docker/")
    try:
        version = docker("version", "--format", "{{.Server.Os}} {{.Server.Version}}", timeout=WAIT_SEC)
    except InfraError as error:
        return Need("Docker", ok=False, detail="installed, but not answering", fix=docker_fix(str(error)))
    system, _, number = version.stdout.decode().strip().partition(" ")
    if system != "linux":
        return Need(
            "Docker", ok=False, detail=f"runs {system} containers, and ours are for Linux",
            fix="right-click Docker's icon in the taskbar and choose: Switch to Linux containers",
        )  # fmt: skip
    return Need("Docker", ok=True, detail=number)


def _claude() -> str | None:
    """The Claude Code program that the agent SDK will use: its own copy first, then the one on the PATH."""
    spec = importlib.util.find_spec("claude_agent_sdk")
    if spec is not None and spec.origin:
        name = "claude.exe" if os.name == "nt" else "claude"
        bundled = Path(spec.origin).parent / "_bundled" / name
        if bundled.is_file():
            return str(bundled)
    return shutil.which("claude")


def _login() -> Need:
    """Reads only whether there is a login. The account itself is never printed."""
    name = "Claude login"
    program = _claude()
    if program is None:
        return Need(name, ok=False, detail="Claude Code not found", fix="https://code.claude.com")
    sign_in = f"{'claude' if shutil.which('claude') else program} auth login"
    try:
        done = subprocess.run([program, "auth", "status", "--json"], capture_output=True, timeout=WAIT_SEC)
        ready = json.loads(done.stdout)["loggedIn"] is True
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return Need(name, ok=False, detail="could not be read", fix=sign_in)
    return Need(name, ok=ready, detail="" if ready else "not logged in", fix=sign_in)


def _play_needs() -> list[Need]:
    base = [_python(), *_short_path(), _package("pillow", "PIL")]
    return [*base, *game_needs()] if ready(base) else base


def _model_count(reply: JsonObject) -> str:
    models = reply.get("data")
    return f"answers, {len(models)} model(s)" if isinstance(models, list) else "answers"


def _speaks(url: str) -> bool:
    try:
        Server(url, "").request("/models", timeout=WAIT_SEC)
    except urllib.error.HTTPError as error:
        return error.code in (401, 403)
    except (OSError, http.client.HTTPException, ValueError):
        return False
    return True


def _openai() -> Need:
    """Asks the server for its list of models, which is free."""
    name = "OpenAI-compatible server"
    if not os.environ.get("OPENAI_API_KEY") and not os.environ.get("OPENAI_BASE_URL"):
        fix = "set OPENAI_API_KEY, or OPENAI_BASE_URL for a server of your own: see docs/models.md"
        return Need(name, ok=False, detail="none chosen", fix=fix)
    try:
        detail = _model_count(Server.from_environment().request("/models", timeout=WAIT_SEC))
    except PlaytesterError as error:
        return Need(name, ok=False, detail=error.message, fix="see docs/models.md")
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            return Need(name, ok=False, detail="refused the key", fix="set OPENAI_API_KEY to a valid key")
        if error.code == 404 and _speaks(f"{openai_url()}/v1"):
            fix = f"export OPENAI_BASE_URL={openai_url()}/v1"
            return Need(name, ok=False, detail="the address lacks /v1 at its end", fix=fix)
        # Not every server lists its models.
        return Need(name, ok=True, detail=f"answers, but has no list of models ({error.code})")
    except (OSError, http.client.HTTPException):
        fix = "start the server, or correct OPENAI_BASE_URL"
        return Need(name, ok=False, detail=f"nothing answers at {openai_url()}", fix=fix)
    except ValueError:
        fix = "correct OPENAI_BASE_URL: it usually ends in /v1"
        return Need(name, ok=False, detail=f"{openai_url()} is not such a server", fix=fix)
    return Need(name, ok=True, detail=detail)


RUNNERS: dict[str, Callable[[], list[Need]]] = {
    CLAUDE_HARNESS: lambda: [_package("claude-agent-sdk", "claude_agent_sdk"), _login()],
    OPENAI_HARNESS: lambda: [_openai()],
}


def _run_needs() -> list[Need]:
    """One way of running a model is enough, so the others are then only optional."""
    ways = [needs() for needs in RUNNERS.values()]
    if any(ready(way) for way in ways):
        return [replace(need, optional=True) for way in ways for need in way]
    return [need for way in ways for need in way]


NEEDS: dict[Goal, Callable[[], list[Need]]] = {
    "play": _play_needs,
    "check": lambda: [_docker()],
    "run": _run_needs,
}


def _through(goal: Goal) -> tuple[Goal, ...]:
    """Each goal also needs everything before it."""
    return GOALS[: GOALS.index(goal) + 1]


def ready(needs: list[Need]) -> bool:
    return all(n.ok or n.optional for n in needs)


def require(goal: Goal, harnesses: Collection[str] = ()) -> None:
    """Stop before slow work starts if something it needs is missing. A run needs only its own harnesses."""
    needs = [] if goal == "play" else NEEDS["check"]()
    if goal == "run":
        needs += [need for harness in sorted(harnesses) for need in RUNNERS[harness]()]
    missing = [n for n in needs if not n.ok]
    if missing:
        lines = "\n".join(line for need in missing for line in need.lines())
        raise InfraError(f"this machine is not ready for that yet\n{lines}\nFor the whole list: {CLI} doctor")


def require_package(name: str, module: str) -> None:
    need = _package(name, module)
    if not need.ok:
        raise InfraError(f"{module} is not installed. Fix: {need.fix}")


def cmd_doctor(args: argparse.Namespace) -> bool:
    """Without a goal, success means that playing works: nobody needs Docker or an account to begin."""
    reachable: list[Goal] = []
    blocked = False
    for goal in _through(args.goal or GOALS[-1]):
        needs = NEEDS[goal]()
        blocked |= not ready(needs)
        print(f"{TITLES[goal]}: {'not yet' if blocked else 'ready'}")
        print("\n".join(line for need in needs for line in need.lines()) + "\n")
        if not blocked:
            reachable.append(goal)
    if reachable:
        print("Try now:")
        for goal in reachable:
            print(f"  {NEXT[goal]}")
        if "run" in reachable:
            print("The last one uses your own plan, credits or server. docs/models.md explains the choice.")
    else:
        print(f"Fix what is MISSING, then run this again: {CLI} doctor")
    return (args.goal or "play") in reachable


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    doctor = commands.add_parser(
        "doctor", help="what works on this machine, what is missing and how to fix it"
    )
    doctor.add_argument("goal", nargs="?", choices=GOALS, help="fail unless this much is ready")
    doctor.set_defaults(run=cmd_doctor)
