"""The records that anyone can beat: the best entry in each task's `records/` folder.

An entry is a file called `<number>_<name>.<ending>`, and the task's tests measure the number again.
Beside the entries, `about.toml` says what the number counts and whether more or less of it is better.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from core.tasks import Task

ENTRY = re.compile(r"(?P<number>\d+(?:\.\d+)?)_(?P<holder>[A-Za-z0-9][A-Za-z0-9-]*)\.[a-z]+")


@dataclass(frozen=True, slots=True)
class Record:
    """`by_program` is true for a search of ours. Until a person beats it, nobody holds the record."""

    task: Task
    title: str
    goal: str
    number: str
    unit: str
    holder: str
    by_program: bool


def entries(folder: Path) -> list[tuple[Decimal, str]]:
    """The number and the holder of every entry in a `records/` folder."""
    found = (ENTRY.fullmatch(file.name) for file in sorted(folder.iterdir()))
    return [(Decimal(entry["number"]), entry["holder"]) for entry in found if entry]


def best(task: Task) -> Record | None:
    """None for a task that keeps no records, or has no entry yet."""
    folder = task.path / "records"
    about = folder / "about.toml"
    if not about.is_file() or not (found := entries(folder)):
        return None
    words = tomllib.loads(about.read_text(encoding="utf-8"))
    if words["better"] not in ("more", "less"):
        raise ValueError(f"{about}: better must be 'more' or 'less', not {words['better']!r}")
    pick = max if words["better"] == "more" else min
    number, holder = pick(found, key=lambda entry: entry[0])
    return Record(
        task,
        str(words["title"]),
        str(words["goal"]),
        f"{number.normalize():f}" if number == number.to_integral() else str(number),
        str(words["unit"]),
        holder,
        holder in words.get("programs", ()),
    )


def hall(tasks: Iterable[Task]) -> list[Record]:
    return [record for task in tasks if (record := best(task))]
