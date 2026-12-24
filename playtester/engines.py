"""Which engine a game uses, and what `playtester init` would write into it. This file only reads.

Each engine is a folder in `adapters/`, described by its adapter.toml:

    title = "Godot 4"
    order = 50                      # optional: of two engines that both fit, the smaller comes first
    fallback = false                # optional: true if it counts only where no other engine fits
    [[detect]]                      # one of these is enough
    file = "project.godot"          # a pattern, looked for in the folder and a few levels below it
    contains = ""                   # optional: a regular expression that must be found in the file
    root = "."                      # the game's folder, seen from the folder of that file
    [[copy]]
    from = "addons/playtester"      # a file or a folder beside adapter.toml
    to = "addons/playtester"        # in the game's folder
    once = false                    # optional: true for a file to be filled in, which is then never touched
    next = ["What only a person can do"]    # {name} and {root} are filled in; before the first table

Beside it is playtester.toml, the settings that `init` writes. What a table cannot say goes into
__init__.py of the same folder, as functions that change nothing. Each is optional.
They use the standard library only:

    def changes(root: Path) -> list[Change]                         # files of the game as they should be
    def copies(root: Path) -> list[tuple[str, str]]                 # more [[copy]], where the place differs
    def find(folder: Path) -> Path | None                           # the game in just this folder
    def name(root: Path) -> str | None                              # what the project calls itself
    def steps(root: Path) -> list[str]                              # more `next`, before the others
    def settings(root: Path) -> str                                 # instead of the file playtester.toml
    def start(settings: Settings) -> tuple[list[str], dict[str, str]]   # when [game] command is missing
    def environment(settings: Settings) -> dict[str, str]   # added to a [game] command
    def contain(settings: Settings) -> Settings                     # what [container] needs for that
    OWN_SCREEN = True                                               # if start() finds a screen by itself
    def by_hand(settings: Settings) -> tuple[list[Path], str]        # where the address goes, and what to say
    def needs(root: Path) -> list[Need]                             # for `playtester doctor`
"""

from __future__ import annotations

import importlib
import json
import os
import re
import tomllib
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from playtester.errors import PlaytesterError
from playtester.install import package

ADAPTERS = Path(__file__).parent / "adapters"
DEEPEST = 3  # folders below the first one
MOST_FOLDERS = 5000
# Never holds the game itself, and can be huge. Folders that start with a dot are left out too.
SKIPPED = {
    *("node_modules", "venv", "__pycache__", "dist", "build", "out", "bin", "obj"),
    *("Library", "Temp", "Intermediate", "Saved", "DerivedDataCache"),
}


@dataclass(frozen=True, slots=True)
class Change:
    """A file of the game as it should be. `path` is absolute, or starts from the game's folder."""

    path: Path
    text: str
    why: str


@dataclass(frozen=True, slots=True)
class Detect:
    file: str
    contains: str = ""
    root: str = "."


@dataclass(frozen=True, slots=True)
class Copy:
    source: str
    target: str
    once: bool = False


@dataclass(frozen=True, slots=True)
class Engine:
    name: str
    title: str
    folder: Path
    detect: tuple[Detect, ...]
    copy: tuple[Copy, ...]
    next: tuple[str, ...]
    order: int = 50
    fallback: bool = False

    def settings(self, root: Path) -> str:
        """The text of playtester.toml for this game."""
        write = self.function("settings")
        if write is None:
            text = (self.folder / "playtester.toml").read_text(encoding="utf-8")
        else:
            text = write(root)
        return fill(text, root, self.game_name(root), toml=True)

    def steps(self, root: Path) -> tuple[str, ...]:
        name = self.game_name(root)
        more = self.function("steps")
        first = more(root) if more is not None else []
        return tuple(fill(step, root, name) for step in (*first, *self.next))

    def game_name(self, root: Path) -> str:
        """What the project calls itself, or else the name of its folder."""
        ask = self.function("name")
        return (ask(root) if ask is not None else None) or root.name

    def copies(self, root: Path) -> Iterator[tuple[Path, Path]]:
        """Each file of the adapter, and where it goes. Leaves out a file that is the person's own by now."""
        more = self.function("copies")
        for one in (*self.copy, *(Copy(*pair) for pair in (more(root) if more is not None else ()))):
            start, target = self.folder / one.source, root / one.target
            if start.is_file():
                files = [(start, target)]
            else:
                inside = [file for file in sorted(start.rglob("*")) if "__pycache__" not in file.parts]
                files = [(file, target / file.relative_to(start)) for file in inside if file.is_file()]
            yield from ((file, goal) for file, goal in files if not (one.once and goal.exists()))

    def changes(self, root: Path) -> list[Change]:
        work = self.function("changes")
        return [] if work is None else list(work(root))

    def function(self, name: str) -> Callable[..., Any] | None:
        """What this engine says in Python, if it says it."""
        module = importlib.import_module(f"playtester.adapters.{self.name}")
        found = getattr(module, name, None)
        # A file of that name, once it was imported, is an attribute of the package as well.
        return found if callable(found) else None

    def find(self, folder: Path) -> Path | None:
        """The game that is in exactly this folder."""
        for detect in self.detect:
            root = _match(detect, folder)
            if root is not None:
                return root
        search = self.function("find")
        return None if search is None else search(folder)


@dataclass(frozen=True, slots=True)
class Found:
    engine: Engine
    root: Path


def fill(text: str, root: Path, name: str, *, toml: bool = False) -> str:
    """Only these three words are replaced, so a template may hold other braces."""

    def value(words: str) -> str:
        return json.dumps(words, ensure_ascii=False)[1:-1] if toml else words

    return (
        text.replace("{package}", value(package()))
        .replace("{name}", value(name))
        .replace("{root}", value(str(root)))
    )


def _engine(file: Path) -> Engine:
    values: dict[str, Any] = tomllib.loads(file.read_text(encoding="utf-8"))
    return Engine(
        name=file.parent.name,
        title=values["title"],
        folder=file.parent,
        detect=tuple(Detect(**one) for one in values.get("detect", [])),
        copy=tuple(Copy(one["from"], one["to"], one.get("once", False)) for one in values.get("copy", [])),
        next=tuple(values.get("next", [])),
        order=values.get("order", 50),
        fallback=values.get("fallback", False),
    )


def engines() -> list[Engine]:
    found = [_engine(file) for file in ADAPTERS.glob("*/adapter.toml")]
    return sorted(found, key=lambda engine: (engine.order, engine.name))


def _levels(start: Path) -> Iterator[tuple[int, Path]]:
    """`start` and the folders below it, the nearest first."""
    level, seen = [start], 0
    for depth in range(DEEPEST + 1):
        below: list[Path] = []
        for folder in level:
            yield depth, folder
            seen += 1
            if seen >= MOST_FOLDERS:
                return
            try:
                with os.scandir(folder) as entries:
                    names = sorted(e.name for e in entries if e.is_dir(follow_symlinks=False))
            except OSError:
                continue
            below += [folder / name for name in names if name not in SKIPPED and not name.startswith(".")]
        level = below


def _match(detect: Detect, folder: Path) -> Path | None:
    """The game's folder, if one of the files says so."""
    for file in sorted(folder.glob(detect.file)):
        root = (file.parent / detect.root).resolve()
        if not detect.contains:
            return root
        try:
            text = file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if re.search(detect.contains, text):
            return root
    return None


def find_games(start: Path, choices: list[Engine]) -> list[Found]:
    """The games nearest to `start`: in it, below it, or else in a folder above it in the same repository."""
    start = start.resolve()
    sure = [engine for engine in choices if not engine.fallback]
    unsure = [engine for engine in choices if engine.fallback]
    return _below(start, sure) or _above(start, sure) or _below(start, unsure)


def _below(start: Path, choices: list[Engine]) -> list[Found]:
    nearest: int | None = None
    found: dict[Path, Found] = {}
    for depth, folder in _levels(start) if choices else ():
        if nearest is not None and depth > nearest:
            break
        for engine in choices:
            root = engine.find(folder)
            if root is not None:
                found.setdefault(root, Found(engine, root))
                nearest = depth
    return list(found.values())


def _above(start: Path, choices: list[Engine]) -> list[Found]:
    """Nothing outside the person's own repository is ever looked at."""
    top = next((folder for folder in (start, *start.parents) if (folder / ".git").exists()), start)
    for folder in start.parents:
        if not folder.is_relative_to(top):
            break
        for engine in choices:
            root = engine.find(folder)
            if root is not None and start.is_relative_to(root):
                return [Found(engine, root)]
    return []


def engine(name: str) -> Engine:
    """The engine called `name`, as [game] engine in playtester.toml says it."""
    return choose(name, engines())[0]


def choose(name: str | None, known: list[Engine]) -> list[Engine]:
    if name is None:
        return known
    chosen = [engine for engine in known if engine.name == name.lower()]
    if not chosen:
        names = ", ".join(engine.name for engine in known)
        raise PlaytesterError(f"There is no adapter for `{name}`.", f"Use one of: {names}")
    return chosen
