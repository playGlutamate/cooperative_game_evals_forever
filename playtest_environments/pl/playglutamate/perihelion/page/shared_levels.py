"""Levels by players, one text file each. The page and `community_levels/level.py` read them here."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from daily import LOOKS, RING_RADIUS
from perihelion.env import clean_aim
from perihelion.physics import HEIGHT, WIDTH, Body, End, Level, Orbit, Ring, fly, places_at

HERE = Path(__file__).resolve().parent.parent / "community_levels"
GITHUB_NAME = re.compile(r"[A-Za-z0-9](?:-?[A-Za-z0-9]){0,38}")
LONGEST_TITLE = 30
# A level that comes in a link. The largest that the page can make has about 700 letters.
LONGEST_TEXT = 2000
MOST_BODIES, MOST_RINGS = 6, 8
# How far the comet glows around its middle while it waits.
COMET = 20.0
# What may lie in the folder without being a level.
OWN = {"README.md", "level.py", "slipknot.jpg", "tests", "__pycache__"}
# The pull of a planet for its size, about as in the game's own levels. `weight=2` doubles it.
PULL = 3250.0

ACROSS, DOWN = (0.0, WIDTH), (0.0, HEIGHT)
AIM = {"angle": (-360.0, 360.0), "power": (0.0, 100.0)}
PLANET = {"x": ACROSS, "y": DOWN, "size": (15.0, 120.0), "weight": (0.2, 3.0)}
MOON = {**PLANET, "distance": (30.0, 700.0), "period": (-60.0, 60.0), "phase": (-360.0, 360.0)}
# What each line may say, and between which numbers. What is in USUAL can be left out.
LINES = {
    "start": {"x": ACROSS, "y": DOWN},
    "planet": PLANET,
    "moon": MOON,
    "ring": {"x": ACROSS, "y": DOWN, "size": (30.0, 80.0)},
    "first": AIM,
    "win": AIM,
}
USUAL = {"planet": {"weight": 1.0}, "moon": {"weight": 1.0, "phase": 0.0}, "ring": {"size": RING_RADIUS}}


class LevelError(ValueError):
    """Something the author of a level can fix."""


@dataclass(frozen=True, slots=True)
class Shared:
    """`win` is a throw that the author says wins, and `first` is where the aim starts.

    `ring_lines` has the line in the file of each ring.
    """

    by: str
    level: Level
    win: tuple[float, float] | None
    first: tuple[float, float] | None
    ring_lines: tuple[int, ...]

    @property
    def proven(self) -> bool:
        return self.win is not None and _clears(self.level, self.win)


@lru_cache(maxsize=1024)
def _clears(level: Level, win: tuple[float, float]) -> bool:
    return fly(level, *win).end is End.CLEARED


def _numbers(kind: str, words: list[str]) -> dict[str, float]:
    allowed, found = LINES[kind], dict(USUAL.get(kind, {}))
    given = set()
    for word in words:
        name, equals, text = word.partition("=")
        if not equals or name not in allowed:
            raise LevelError(f"`{word}` is not something a {kind} has. It has {', '.join(allowed)}")
        if name in given:
            raise LevelError(f"{name} is there twice")
        given.add(name)
        try:
            value = float(text)
        except ValueError:
            raise LevelError(f"{name} must be a number, and this is `{text}`") from None
        low, high = allowed[name]
        if not low <= value <= high:
            raise LevelError(f"{name} must be between {low:g} and {high:g}")
        found[name] = value
    if missing := [name for name in allowed if name not in found]:
        raise LevelError(f"this {kind} still needs {' and '.join(f'{name}=' for name in missing)}")
    return found


def _body(kind: str, words: list[str]) -> Body:
    if not words or words[0] not in LOOKS:
        raise LevelError(f"after `{kind}` comes how it looks: {', '.join(LOOKS)}")
    n = _numbers(kind, words[1:])
    mass = PULL * n["size"] * n["size"] * n["weight"]
    if kind == "planet":
        return Body(n["x"], n["y"], n["size"], mass, words[0])
    if abs(n["period"]) < 4:
        raise LevelError("a moon needs 4 seconds or more for a round. A minus sign turns it clockwise")
    orbit = Orbit(n["x"], n["y"], n["distance"], n["phase"], n["period"])
    return Body(0.0, 0.0, n["size"], mass, words[0], orbit)


def read_level(text: str, *, need_rings: bool = True) -> Shared:
    about: dict[str, str] = {}
    bodies: list[Body] = []
    rings: list[tuple[int, Ring]] = []
    points: dict[str, tuple[float, float]] = {}
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line[0] in ";#":
            continue
        name, equals, value = (part.strip() for part in line.partition("="))
        if equals and name in ("title", "by"):
            about[name] = unicodedata.normalize("NFC", value)
            continue
        # `x = 150, y = 450` is as clear as `x=150 y=450`.
        kind, *words = re.sub(r",(?=\s|$)", " ", re.sub(r"\s*=\s*", "=", line)).split()
        try:
            if kind in ("planet", "moon"):
                bodies.append(_body(kind, words))
            elif kind == "ring":
                n = _numbers(kind, words)
                rings.append((number, Ring(n["x"], n["y"], n["size"])))
            elif kind in ("start", "first", "win"):
                if kind in points:
                    raise LevelError(f"there is already a `{kind}` line")
                n = _numbers(kind, words)
                points[kind] = (n["x"], n["y"]) if kind == "start" else clean_aim(n["angle"], n["power"])
            else:
                raise LevelError(f"`{kind}` is unknown. A line begins with title=, by=, {', '.join(LINES)}")
        except LevelError as error:
            raise LevelError(f"line {number}: {error}") from None
    for name in ("title", "by"):
        if not about.get(name):
            raise LevelError(f"add a line `{name}=...` at the top")
    if len(about["title"]) > LONGEST_TITLE:
        raise LevelError(f"a title has at most {LONGEST_TITLE} letters")
    if not about["title"].isprintable() or _piles_up(about["title"]):
        raise LevelError("a title takes letters, digits, spaces and signs: no tabs, and no piles of accents")
    if not GITHUB_NAME.fullmatch(about["by"]):
        raise LevelError("`by=` takes your GitHub name, without the @")
    if "start" not in points:
        raise LevelError("add where the comet waits: `start x=150 y=450`")
    if not 1 <= len(bodies) <= MOST_BODIES:
        raise LevelError(f"a level has 1 to {MOST_BODIES} planets and moons, and this has {len(bodies)}")
    if not rings and need_rings:
        raise LevelError("it has no ring yet. `level.py rings` finds good places for some")
    if len(rings) > MOST_RINGS:
        raise LevelError(f"a level has at most {MOST_RINGS} rings, and this has {len(rings)}")
    x, y = points["start"]
    for body, (bx, by) in zip(bodies, places_at(tuple(bodies), 0), strict=True):
        if (bx - x) ** 2 + (by - y) ** 2 <= (body.radius + COMET) ** 2:
            raise LevelError(f"the comet starts inside the {body.look} planet, or touches it")
    for number, ring in rings:
        if (ring.x - x) ** 2 + (ring.y - y) ** 2 < (ring.radius + COMET) ** 2:
            raise LevelError(f"line {number}: this ring touches the waiting comet, so every throw threads it")
    level = Level("shared", about["title"], (x, y), tuple(bodies), tuple(ring for _, ring in rings))
    first = points.get("first")
    if first and rings and _clears(level, first):
        raise LevelError("its `first` throw wins already, so there would be nothing to find out")
    return Shared(about["by"], level, points.get("win"), first, tuple(line for line, _ in rings))


def _piles_up(text: str) -> bool:
    """Two marks in a row, on top of the letter before them. Some languages need one."""
    marks = [unicodedata.category(letter) in ("Mn", "Me") for letter in text]
    return any(a and b for a, b in pairwise(marks))


def open_level(file: Path, *, need_rings: bool = True) -> Shared:
    try:
        text = file.read_text(encoding="utf-8-sig")
    except FileNotFoundError as error:
        raise LevelError(f"there is no file at {file}") from error
    except UnicodeDecodeError as error:
        raise LevelError("save the file as plain text, in UTF-8") from error
    return _read(text) if need_rings else read_level(text, need_rings=False)


_read = lru_cache(maxsize=64)(read_level)


def home(by: str) -> Path:
    return HERE / by[:2].lower() / by.lower()


def shelf() -> dict[str, Path]:
    """Every level, by the name that the page asks for it with, such as `pl/playglutamate/snowball`."""
    # Windows also finds .TXT, which the site, built on Linux, would not.
    files = [file for file in sorted(HERE.glob("*/*/*.txt")) if file.suffix == ".txt"]
    return {file.relative_to(HERE).with_suffix("").as_posix(): file for file in files}


def strays() -> list[Path]:
    """Files that are neither on the shelf nor part of this folder: levels that nobody would ever see."""
    shown = set(shelf().values())
    return [
        file
        for file in sorted(HERE.rglob("*"))
        if file.is_file()
        and file not in shown
        and not file.name.startswith(".")
        and file.relative_to(HERE).parts[0] not in OWN
    ]


def belongs(stray: Path) -> str:
    where = "<first two letters>/<your github name>/<level>.txt, with small letters"
    try:
        name = re.sub(r"[^a-z0-9]+", "_", stray.stem.lower()).strip("_") or "level"
        where = f"{home(open_level(stray).by).relative_to(HERE).as_posix()}/{name}.txt"
    except (LevelError, OSError):
        pass
    return f"nobody would see it in this place. Move it to {where}"


def asked_for(data: dict[str, object]) -> Shared:
    """A level on the shelf by its `id`, or one that somebody made on the page, by its whole `text`."""
    if "text" not in data:
        return find(data.get("id"))
    text = data["text"]
    if not isinstance(text, str) or len(text) > LONGEST_TEXT:
        raise LevelError(f"a level is a text of at most {LONGEST_TEXT} letters")
    return _read(text)


def find(name: object) -> Shared:
    # Looked up, never joined onto a path.
    file = shelf().get(name) if isinstance(name, str) else None
    if file is None:
        raise LevelError("there is no such level")
    return open_level(file)
