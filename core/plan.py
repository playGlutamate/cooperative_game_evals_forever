"""Which CI jobs a pull request needs: `python -m core.plan HEAD^1`. Without a commit, all, as for main.

It needs nothing installed. Whatever it does not know counts as a change to everything.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass, fields
from pathlib import Path

from core import tasks
from core.affected import affected, changed_attempts, changed_files, is_harmless, reaches_every_task

GAMES = "playtest_environments/"
# The job `slow-tests` has the grader tests of this game, and checks these two tasks alone on a machine.
SLOW_GAME = "dendrology_battle"
SLOW_TASKS = ("patch_turbosmak", "patch_turbosmak_no_emulator")
# What the job `browser` builds and compares with the recorded battles.
BROWSER_PARTS = tuple(f"{GAMES}pl/playglutamate/{SLOW_GAME}/{part}/" for part in ("browser", "environment"))
# The job `other-systems` plays, films and tests these on Windows and macOS.
PORTABLE_GAMES = ("carrot_count_sheep_level_1", "deeproot", "wickerwood")
PLAIN = re.compile(r"[\w./-]+")


@dataclass(frozen=True, slots=True)
class Plan:
    """`tests` is what pytest gets. Nothing means its own list, which is everything."""

    tests: str = ""
    games: bool = True
    slow: bool = True
    tasks: bool = True
    systems: bool = True
    browser: bool = True


def _games() -> list[Path]:
    return sorted(p for p in tasks.ENVIRONMENTS.glob("*/*/*") if p.is_dir())


def _mentions(game: Path, other: str) -> bool:
    """Whether a program in one game uses files of the other."""
    kinds = {".py", ".toml", ".sh", ".js", ".html", ""}
    return any(
        other in file.read_text(encoding="utf-8", errors="replace")
        for file in game.rglob("*")
        if file.suffix in kinds and "rollouts" not in file.parts and file.is_file()
    )


def make_plan(changed: Iterable[str]) -> Plan:
    files = list(changed)
    here = {game.relative_to(tasks.ENVIRONMENTS.parent).as_posix(): game for game in _games()}
    touched = {"/".join(file.split("/")[:4]) for file in files if file.startswith(GAMES)}
    outside = [file for file in files if not file.startswith(GAMES)]
    chosen, _ = affected(files, tasks.all_tasks())
    check_all = not files or any(map(reaches_every_task, files))
    # `core/` has parts that no check uses, but the tests of the games do.
    test_all = check_all or not touched <= here.keys() or not all(map(is_harmless, outside))
    if not test_all:
        names = {here[game].name for game in touched}
        touched |= {path for path, game in here.items() if any(_mentions(game, name) for name in names)}
    names = {game.rsplit("/", 1)[-1] for game in touched}
    tests = " ".join(["tests", *sorted(touched)])
    return Plan(
        tests="" if test_all or not PLAIN.fullmatch(tests.replace(" ", "")) else tests,
        games=test_all or bool(touched),
        slow=check_all or SLOW_GAME in names or any(t.path.name in SLOW_TASKS for t in chosen),
        tasks=any(t.path.name not in SLOW_TASKS for t in chosen)
        or bool(changed_attempts(files)),  # That job also grades attempts again.
        systems=test_all or any(f.startswith("tests/") for f in files) or bool(names & set(PORTABLE_GAMES)),
        browser=check_all or any(f.startswith(BROWSER_PARTS) for f in files),
    )


def main() -> None:
    plan = make_plan(changed_files(sys.argv[1])) if len(sys.argv) > 1 else Plan()
    lines = []
    for field in fields(plan):
        value = getattr(plan, field.name)
        lines.append(f"{field.name}={str(value).lower() if isinstance(value, bool) else value}")
    print("\n".join(lines))
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as file:
            file.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
