"""Notices when a game changes under tasks that have been attempted.

A rollout is tied to its task by the hash of `task/`. But the task's Dockerfiles also copy files from the
game's `environment/`, which that hash does not see. So `<game>/seal.json` keeps, for each version of the game
and each task with posted rollouts, a digest of the files that the task copies. If one of them changes, the
version must go up. Rollouts of an older version still count for the tasks whose files are the same today.

A task may also copy files from the `environment/` of another game. They count for the task's own game.

The seal lies beside `environment/`, where no task copies it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tomllib
from pathlib import Path

from core import tasks
from core.errors import UsageError, suggest

SEAL = "seal.json"
type Seals = dict[str, dict[str, str]]  # version, then task, then digest
# The other kind, bind, shows the repository to a command. It is also what Docker takes if no type is named.
SAFE_MOUNT = re.compile(r"(?:^|,)type=(?:cache|tmpfs|secret|ssh)(?:,|$)")
IGNORED = {"__pycache__", ".DS_Store", "rollouts"}  # as in .dockerignore


def _instructions(text: str) -> list[str]:
    """One line for each instruction. Docker drops comment lines, also inside a continued one."""
    kept = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
    return re.sub(r"\\[ \t]*\n", " ", "\n".join(kept)).splitlines()


def sources(dockerfile: Path) -> list[str]:
    """What it copies out of the repository, as paths from the root.

    Refuses every form that it does not read, since a file that it overlooked could change unseen.
    """
    found: list[str] = []
    for line in _instructions(dockerfile.read_text(encoding="utf-8")):
        name, _, rest = line.strip().partition(" ")
        name = name.upper()
        unread = ""
        if name == "ONBUILD":
            unread = "ONBUILD"
        elif name in ("COPY", "ADD", "RUN") and "<<" in rest:
            unread = "a here-document"
        elif name == "RUN" and any(not SAFE_MOUNT.search(m) for m in re.findall(r"--mount=(\S*)", rest)):
            unread = "a bind mount"
        elif name in ("COPY", "ADD"):
            words = rest.split()
            flags = [word for word in words if word.startswith("--")]
            sources = [word for word in words if not word.startswith("--")][:-1]
            if any(flag.startswith("--from") for flag in flags):
                continue
            if words and "[" in rest:
                unread = "the form with brackets"
            elif any("$" in source for source in sources):
                unread = "a variable in a source"
            elif any(source.strip("./") == "" for source in sources):
                unread = "the whole repository as a source"
            found += [source for source in sources if "://" not in source]
        if unread:
            raise UsageError(
                f"{dockerfile.parent.parent.parent.name}: core/seal.py cannot tell which files its "
                f"{dockerfile.parent.name}/Dockerfile copies, because of {unread}. "
                "Write plain paths: COPY <from> <to>"
            )
    return found


def _of_a_game(file: Path) -> bool:
    """Whether it lies in the environment/ of any game: <domain>/<owner>/<game>/environment/..."""
    return file.is_relative_to(tasks.ENVIRONMENTS) and (
        file.relative_to(tasks.ENVIRONMENTS).parts[3:4] == ("environment",)
    )


def _name(file: Path, environment: Path) -> str:
    """Short for the task's own game, and from the folder of all games for another one."""
    base = environment if file.is_relative_to(environment) else tasks.ENVIRONMENTS
    return file.relative_to(base).as_posix()


def copied_files(task: Path) -> set[Path]:
    """The files of any game's environment that end up in one of the task's containers."""
    root = tasks.ENVIRONMENTS.parent
    files: set[Path] = set()
    for dockerfile in sorted((task / "task").rglob("Dockerfile")):
        for source in sources(dockerfile):
            pattern = source.strip("/")
            for path in root.glob(pattern) if pattern else ():
                inside = path.rglob("*") if path.is_dir() else (path,)
                files |= {
                    p for p in inside
                    if p.is_file() and _of_a_game(p) and not IGNORED & set(p.parts)
                }  # fmt: skip
    return files


def digest(task: Path, environment: Path) -> str:
    """Covers every file that the task copies, by name and content."""
    total = hashlib.sha256()
    for name, file in sorted((_name(file, environment), file) for file in copied_files(task)):
        total.update(name.encode() + b"\0")
        total.update(hashlib.sha256(file.read_bytes()).digest())
    return "sha256:" + total.hexdigest()


def version(environment: Path) -> str:
    return str(tomllib.loads((environment / "environment.toml").read_text(encoding="utf-8"))["version"])


def _attempted(environment: Path) -> list[Path]:
    """The game's tasks that have posted rollouts, and copy something from a game."""
    found = environment.parent.glob("derived_tasks/*/rollouts/*/*/rollout.json")
    return sorted(t for t in {p.parents[3] for p in found} if copied_files(t))


def _read(environment: Path) -> Seals:
    file = environment.parent / SEAL
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}


def problem(environment: Path) -> str | None:
    """Why posted rollouts may have been made with other files than today's, or None."""
    game, now = environment.parent.name, version(environment)
    kept = _read(environment).get(now, {})
    attempted = _attempted(environment)
    seal_it = f"`uv run python -m core.cli seal {game}`"
    if changed := [t.name for t in attempted if t.name in kept and kept[t.name] != digest(t, environment)]:
        return (
            f"files that {', '.join(changed)} copies from environment/, of this game or another, are not "
            f"those of version {now}. Undo the change, or raise `version` in {game}'s "
            f"environment.toml and run {seal_it}. Rollouts of these tasks "
            "at the old version then stop counting"
        )
    if new := [t.name for t in attempted if t.name not in kept]:
        return f"{', '.join(new)} at version {now} is not sealed. Run {seal_it}"
    return None


def seal(environment: Path) -> bool:
    """Seal what is new. False if there was nothing new. Never hides a change under the same version."""
    seals, now = _read(environment), version(environment)
    kept = seals.setdefault(now, {})
    before = dict(kept)
    for task in _attempted(environment):
        kept.setdefault(task.name, digest(task, environment))
        if kept[task.name] != digest(task, environment):
            raise UsageError(f"{environment.parent.name}: {problem(environment)}")
    if kept == before:
        return False
    text = json.dumps(seals, indent=2) + "\n"
    (environment.parent / SEAL).write_text(text, encoding="utf-8", newline="\n")
    return True


def is_current(task: tasks.Task, environment_version: str) -> bool:
    """Whether a rollout made with this version of the game met the same files as one made today."""
    environment = task.environment_dir
    if environment_version == task.environment_version() or not copied_files(task.path):
        return True
    then = _read(environment).get(environment_version, {}).get(task.path.name)
    return then == digest(task.path, environment)


def cmd_seal(args: argparse.Namespace) -> bool:
    found = {
        p.parent.parent.name: p.parent for p in tasks.ENVIRONMENTS.glob("*/*/*/environment/environment.toml")
    }
    if args.game not in found:
        raise UsageError(f"there is no game called {args.game!r}. {suggest(args.game, sorted(found))}")
    environment = found[args.game]
    if not _attempted(environment):
        print(f"{args.game} needs no seal: no task has a posted rollout, so you can change it freely")
        return True
    done = "is now sealed" if seal(environment) else "was sealed already"
    print(f"{args.game} {done} at version {version(environment)}")
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    sealing = commands.add_parser("seal", help="note the files of a game that has posted rollouts")
    sealing.add_argument("game", help="the folder name of the game")
    sealing.set_defaults(run=cmd_seal)
