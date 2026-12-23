"""Boards that people can enter too: see the best, start a try, measure it and hand it in.

A task has a board if there is a `record.toml` beside its `task/`. It names the program that measures a file
and prints JSON, and `records/` holds the entries, each named by its value and by who made it.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from core import tasks
from core.errors import UsageError, suggest
from interfaces.serialization import JsonObject

SCHEMA = "cge-record/1"
SITE = "https://github.com/playGlutamate/cooperative_game_evals_forever/new/main"
CLI = "uv run python -m core.cli record"
NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")


@dataclass(frozen=True, slots=True)
class Entry:
    value: float
    author: str
    file: Path


@dataclass(frozen=True, slots=True)
class Board:
    folder: Path
    title: str
    goal: str
    make: str
    """What an entry is, as in "You make ..."."""
    unit: str
    more_is_better: bool
    mark: float
    digits: str
    """How a value is written in a file name, as Python formats it: `.2f` or `04.0f`."""
    suffix: str
    start: str
    """A first try to improve. It can be measured, but does not have to pass."""
    measure: str
    key: str
    look: str = ""
    """A program that shows a file, and what to write behind the file's name."""
    look_at: str = ""
    programs: tuple[str, ...] = ()
    """Authors that are search programs of ours. Until a person beats them, nobody holds the record."""

    @property
    def name(self) -> str:
        return self.folder.name

    @property
    def draft(self) -> str:
        return f"{self.name}.local{self.suffix}"  # git leaves *.local.* alone

    def written(self, value: float) -> str:
        return format(value, self.digits)

    def said(self, value: float) -> str:
        number = f"{value:g}" if self.digits.endswith(".0f") else self.written(value)
        return f"{number} {self.unit}"

    @property
    def limit(self) -> str:
        return f"{'at least' if self.more_is_better else 'at most'} {self.said(self.mark)}"

    def beats(self, one: float, other: float) -> bool:
        return one > other if self.more_is_better else one < other

    def passes(self, value: float) -> bool:
        return not self.beats(self.mark, value)

    def entries(self) -> list[Entry]:
        """The best first."""
        found = []
        for file in (self.folder / "records").glob(f"*{self.suffix}"):
            value, _, author = file.name.removesuffix(self.suffix).partition("_")
            found.append(Entry(float(value), author, file))
        return sorted(found, key=lambda e: (-e.value if self.more_is_better else e.value, e.author))

    def leader(self) -> str:
        entries = self.entries()
        return (
            f"{self.said(entries[0].value)}, by {self.made_by(entries[0])}"
            if entries
            else "nobody has entered yet"
        )

    def made_by(self, entry: Entry) -> str:
        return "a search program of ours" if entry.author in self.programs else entry.author


def load(file: Path) -> Board:
    data: JsonObject = tomllib.loads(file.read_text(encoding="utf-8"))
    if data.pop("schema", None) != SCHEMA:
        raise ValueError(f"{file}: expected schema {SCHEMA}")
    better = data.pop("better")
    if better not in ("more", "less"):
        raise ValueError(f"{file}: better must be more or less")
    programs = tuple(data.pop("programs", ()))
    return Board(folder=file.parent, more_is_better=better == "more", programs=programs, **data)


def boards() -> dict[str, Board]:
    files = sorted(tasks.ENVIRONMENTS.glob("*/*/*/derived_tasks/*/record.toml"))
    return {board.name: board for board in map(load, files)}


def find(name: str) -> Board:
    found = boards()
    if name not in found:
        raise UsageError(f"there is no record to beat called {name!r}. {suggest(name, list(found))}")
    return found[name]


def measure(board: Board, file: Path) -> tuple[float, str]:
    """The value, and what keeps the file off the board whatever its value, if anything does."""
    if not file.is_file():
        raise UsageError(f"there is no file {file}. To get one to start from: {CLI} {board.name}")
    done = subprocess.run(
        [sys.executable, str(board.folder / board.measure), str(file.resolve())],
        capture_output=True,
        text=True,
    )
    if done.returncode != 0:
        raise UsageError(done.stderr.strip() or f"{board.measure} stopped without a word")
    answer: JsonObject = json.loads(done.stdout.strip().splitlines()[-1])
    # Compared as it is written, so that a file is worth what its name says.
    return float(board.written(answer[board.key])), str(answer.get("problem", ""))


def _show(board: Board) -> None:
    print(f"{board.title}. {board.goal}\nYou make {board.make}.\n")
    for place, entry in enumerate(board.entries(), 1):
        print(f"  {place}. {board.said(entry.value)}, by {board.made_by(entry)}")
    print(f"\nTo enter: {board.limit}.")


def _begin(board: Board) -> None:
    _show(board)
    page = (board.folder / "task" / "instruction.md").relative_to(tasks.ENVIRONMENTS.parent).as_posix()
    draft = Path(board.draft)
    if not draft.exists():
        draft.write_text(board.start, encoding="utf-8")
        print(f"\nWrote {draft}, a poor first try. Improve it, then measure it:")
    else:
        print(f"\nYour {draft} is already here. To measure it:")
    print(f"  {CLI} {board.name} {draft}\n\nThe rules and the format: {page}")


def _judge(board: Board, file: Path) -> tuple[float, str]:
    """Says how good a file is. Returns its value, and why it cannot enter, if it cannot."""
    value, problem = measure(board, file)
    entries = board.entries()
    print(f"{board.said(value)}. To beat: {board.leader()}.")
    if not problem and not board.passes(value):
        problem = f"it takes {board.limit}"
    if not problem and (not entries or board.beats(value, entries[0].value)):
        print("That is a new record!")
    elif not problem:
        place = 1 + sum(not board.beats(value, e.value) for e in entries)
        print(f"That is good for place {place}.")
    return value, problem


def _enter(board: Board, file: Path, author: str) -> None:
    if not NAME.fullmatch(author):
        raise UsageError(f"{author!r} is not a GitHub name: letters, digits and hyphens")
    value, problem = _judge(board, file)
    if problem:
        raise UsageError(f"this cannot enter yet: {problem}")
    data = file.read_bytes()
    if same := next((e for e in board.entries() if e.file.read_bytes() == data), None):
        raise UsageError(f"this very file is on the board already, by {same.author}")
    target = board.folder / "records" / f"{board.written(value)}_{author}{board.suffix}"
    if target.exists():
        raise UsageError(f"{target.name} is on the board already. A tie does not replace it")
    target.write_bytes(data)
    path = target.relative_to(tasks.ENVIRONMENTS.parent)
    print(
        f"\nWrote {path.as_posix()}\n\n"
        "Send that file as a pull request, and say how you made it.\n"
        "Without git: sign in to GitHub, open this link, paste the file's text, and press Commit changes:\n"
        f"  {SITE}/{path.parent.as_posix()}?filename={path.name}\n"
        "With git: docs/first-contributions.md#how-to-send-a-change"
    )


def cmd_record(args: argparse.Namespace) -> bool:
    if args.task is None:
        for board in boards().values():
            print(
                f"{board.name}: {board.title.lower()}\n  You make {board.make}.\n  To beat: {board.leader()}.\n"
            )
        print(f"Start with one: {CLI} <name>\nHow it works, also for your coding agent: docs/records.md")
        return True
    board = find(args.task)
    if args.file is None:
        if args.enter is not None:
            raise UsageError("say which file to enter")
        _begin(board)
    elif args.enter is not None:
        _enter(board, args.file, args.enter)
    else:
        _, problem = _judge(board, args.file)
        if problem:
            print(f"It cannot enter yet: {problem}.")
        else:
            print(f"To enter it: {CLI} {board.name} {args.file.as_posix()} --enter <your GitHub name>")
        if board.look:
            script = (board.folder / board.look).relative_to(tasks.ENVIRONMENTS.parent).as_posix()
            print(f"To see it: uv run python {script} {args.file.as_posix()} {board.look_at}".rstrip())
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    record = commands.add_parser("record", help="beat a record, yourself or with your agent")
    record.add_argument("task", nargs="?", help="which one. Without it: all")
    record.add_argument("file", nargs="?", type=Path, help="your try, to measure. Without it: a first try")
    record.add_argument("--enter", metavar="NAME", help="put the file on the board under your GitHub name")
    record.set_defaults(run=cmd_record)
