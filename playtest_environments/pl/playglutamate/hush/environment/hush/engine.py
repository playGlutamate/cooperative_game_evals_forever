"""The rules of HUSH: one submarine, four stations, and a beast that hunts by sound. Pure functions only."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
from enum import StrEnum
from functools import lru_cache
from pathlib import Path

type Cell = tuple[int, int]

DIRECTIONS: dict[str, Cell] = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

AIR = 22
BATTERY = 20
HULL = 2
DECOYS = 3
DECOY_RANGE = 8
DECOY_ROUNDS = 2
PING_RADIUS = 4
BEAST_SPEED = 6
BEAST_STROLL = 2
STUNNED_ROUNDS = 3
TRAIL = 14

# How far away the beast can hear each sound, in steps up, down, left and right.
PING_LOUDNESS = 10
WINCH_LOUDNESS = 16
DECOY_LOUDNESS = 16
BUMP_LOUDNESS = 8


class Station(StrEnum):
    """In the order they act. After the helm, the world moves."""

    SONAR = "sonar"
    CHART = "chart"
    ENGINE = "engine"
    HELM = "helm"


class Gear(StrEnum):
    SILENT = "silent"
    CRUISE = "cruise"
    SPRINT = "sprint"


@dataclass(frozen=True, slots=True)
class GearSpec:
    steps: int
    loudness: int
    battery: int


GEARS: dict[Gear, GearSpec] = {
    Gear.SILENT: GearSpec(steps=1, loudness=2, battery=0),
    Gear.CRUISE: GearSpec(steps=3, loudness=6, battery=1),
    Gear.SPRINT: GearSpec(steps=5, loudness=10, battery=3),
}


class Mood(StrEnum):
    ASLEEP = "asleep"
    HUNTING = "hunting"
    SEARCHING = "searching"
    RETURNING = "returning"
    STUNNED = "stunned"


class Outcome(StrEnum):
    PLAYING = "playing"
    WON = "won"
    SUNK = "sunk"
    NO_AIR = "no_air"


@dataclass(frozen=True, slots=True)
class Level:
    """`grid` is the real cave. `chart` is the old map, which lacks the rocks that fell later."""

    grid: tuple[str, ...]
    chart: tuple[str, ...]
    start: Cell
    lair: Cell
    exit: Cell
    divers: tuple[Cell, ...]

    def is_rock(self, cell: Cell) -> bool:
        x, y = cell
        return not (0 <= y < len(self.grid) and 0 <= x < len(self.grid[0])) or self.grid[y][x] == "#"


@dataclass(frozen=True, slots=True)
class Sound:
    source: str
    at: Cell
    loudness: int


@dataclass(frozen=True, slots=True)
class Dive:
    """Everything that can change, plus what happened in the last round, for the screens and the renderers."""

    sub: Cell
    beast: Cell
    mood: Mood = Mood.ASLEEP
    target: Cell | None = None
    stunned: int = 0
    station: Station = Station.SONAR
    gear: Gear = Gear.SILENT
    # The noise the crew made last round. It decides how well the hydrophone hears now.
    ran: Gear = Gear.SILENT
    pinged: bool = False
    divers: tuple[Cell, ...] = ()
    rescued: int = 0
    air: int = AIR
    battery: int = BATTERY
    hull: int = HULL
    decoys: int = DECOYS
    decoy: Cell | None = None
    decoy_left: int = 0
    outcome: Outcome = Outcome.PLAYING
    sub_path: tuple[Cell, ...] = ()
    beast_path: tuple[Cell, ...] = ()
    trail: tuple[Cell, ...] = ()
    sounds: tuple[Sound, ...] = ()
    events: tuple[str, ...] = ()


def parse_level(text: str) -> Level:
    rows = [line for line in text.splitlines() if line and not line.startswith(";")]
    if len({len(row) for row in rows}) != 1:
        raise ValueError("every row of a level must have the same length")
    found: dict[str, list[Cell]] = {}
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char not in "#.RSDLE":
                raise ValueError(f"unknown tile {char!r} at {x},{y}")
            found.setdefault(char, []).append((x, y))
    for char in "SLE":
        if len(found.get(char, [])) != 1:
            raise ValueError(f"a level needs exactly one {char}")

    def drawn(row: str, *, real: bool) -> str:
        return "".join("#" if c == "#" or (real and c == "R") else "." for c in row)

    return Level(
        grid=tuple(drawn(row, real=True) for row in rows),
        chart=tuple(drawn(row, real=False) for row in rows),
        start=found["S"][0],
        lair=found["L"][0],
        exit=found["E"][0],
        divers=tuple(found.get("D", [])),
    )


def load_level(path: Path) -> Level:
    return parse_level(path.read_text(encoding="utf-8"))


def begin(level: Level) -> Dive:
    return Dive(sub=level.start, beast=level.lair, divers=level.divers, trail=(level.lair,))


def distance(a: Cell, b: Cell) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


@lru_cache(maxsize=4096)
def distances(level: Level, goal: Cell) -> dict[Cell, int]:
    """Swimming distance to `goal` from every cell that can reach it."""
    found = {goal: 0}
    queue = deque([goal])
    while queue:
        x, y = queue.popleft()
        for dx, dy in DIRECTIONS.values():
            cell = (x + dx, y + dy)
            if cell not in found and not level.is_rock(cell):
                found[cell] = found[(x, y)] + 1
                queue.append(cell)
    return found


def swim(level: Level, start: Cell, goal: Cell, steps: int) -> tuple[Cell, ...]:
    """The cells a swimmer enters on a shortest way to `goal`. Ties go up, down, left, then right.

    There are none if rock closes off every way there.
    """
    away = distances(level, goal)
    if start not in away:
        return ()
    path: list[Cell] = []
    at = start
    while len(path) < steps and at != goal:
        around = [(at[0] + dx, at[1] + dy) for dx, dy in DIRECTIONS.values()]
        at = min((c for c in around if c in away), key=lambda c: away[c])
        path.append(at)
    return tuple(path)


def ping(dive: Dive) -> Dive:
    return replace(dive, pinged=True)


def fire_decoy(level: Level, dive: Dive, direction: str) -> Dive:
    """It flies straight until rock or its range stops it, then rings in this round and the next."""
    dx, dy = DIRECTIONS[direction]
    at = dive.sub
    for _ in range(DECOY_RANGE):
        ahead = (at[0] + dx, at[1] + dy)
        if level.is_rock(ahead):
            break
        at = ahead
    return replace(dive, decoys=dive.decoys - 1, decoy=at, decoy_left=DECOY_ROUNDS)


def steer(level: Level, dive: Dive, path: tuple[str, ...]) -> Dive:
    """The helm's move, and with it the whole round: the submarine, then the sounds, then the beast."""
    spec = GEARS[dive.gear]
    if len(path) > spec.steps:
        raise ValueError(f"{dive.gear.value} allows {spec.steps} steps, not {len(path)}")
    sounds = [Sound("ping", dive.sub, PING_LOUDNESS)] if dive.pinged else []
    events: list[str] = []
    at, passed, divers = dive.sub, [dive.sub], list(dive.divers)
    bitten = won = False
    for name in path:
        dx, dy = DIRECTIONS[name]
        ahead = (at[0] + dx, at[1] + dy)
        if level.is_rock(ahead):
            sounds.append(Sound("bump", at, BUMP_LOUDNESS))
            events.append("bump")
            break
        at = ahead
        passed.append(at)
        if at in divers:
            divers.remove(at)
            sounds.append(Sound("winch", at, WINCH_LOUDNESS))
            events.append("rescue")
        if at == dive.beast and dive.mood is not Mood.STUNNED:
            bitten = True
            break
        if at == level.exit and not divers:
            won = True
            break
    if path:
        sounds.append(Sound("engine", at, spec.loudness))
    if dive.decoy is not None:
        sounds.append(Sound("decoy", dive.decoy, DECOY_LOUDNESS))
    after = replace(
        dive,
        sub=at,
        station=Station.SONAR,
        ran=dive.gear if path else Gear.SILENT,
        pinged=False,
        divers=tuple(divers),
        rescued=len(level.divers) - len(divers),
        battery=dive.battery - (spec.battery if path else 0),
        air=dive.air - 1,
        sub_path=tuple(passed),
        beast_path=(dive.beast,),
        sounds=tuple(sounds),
        events=tuple(events),
    )
    if won:
        return replace(after, outcome=Outcome.WON, events=(*events, "escape"))
    after = _bite(after) if bitten else _beast_turn(level, after)
    left = max(0, after.decoy_left - 1)
    after = replace(after, decoy_left=left, decoy=after.decoy if left else None)
    if after.outcome is Outcome.PLAYING and after.air == 0:
        return replace(after, outcome=Outcome.NO_AIR, events=(*after.events, "no_air"))
    return after


def _beast_turn(level: Level, dive: Dive) -> Dive:
    if dive.stunned:
        left = dive.stunned - 1
        return replace(dive, stunned=left, mood=Mood.STUNNED if left else Mood.SEARCHING, target=None)
    heard = [s for s in dive.sounds if distance(s.at, dive.beast) <= s.loudness]
    if heard:
        # The sound that is loudest where the beast is. The newest wins a tie.
        best = max(enumerate(heard), key=lambda s: (s[1].loudness - distance(s[1].at, dive.beast), s[0]))[1]
        if dive.mood is Mood.ASLEEP:
            return replace(dive, mood=Mood.HUNTING, target=best.at, events=(*dive.events, "wakes"))
        return _swim_to(level, replace(dive, mood=Mood.HUNTING, target=best.at), BEAST_SPEED)
    match dive.mood:
        case Mood.ASLEEP:
            return dive
        case Mood.HUNTING:
            return _swim_to(level, dive, BEAST_SPEED)
        case Mood.SEARCHING | Mood.STUNNED:
            return replace(dive, mood=Mood.RETURNING, target=level.lair)
        case Mood.RETURNING:
            return _swim_to(level, dive, BEAST_STROLL)


def _swim_to(level: Level, dive: Dive, speed: int) -> Dive:
    if dive.target is None:
        raise ValueError("a swimming beast needs a target")
    # Still on top of the submarine, for example after chewing: it bites and goes nowhere.
    path = () if dive.sub == dive.beast else swim(level, dive.beast, dive.target, speed)
    caught = dive.sub == dive.beast or dive.sub in path
    if dive.sub in path:
        path = path[: path.index(dive.sub) + 1]
    at = path[-1] if path else dive.beast
    trail = (*dive.trail, *path)[-TRAIL:]
    moved = replace(dive, beast=at, beast_path=(dive.beast, *path), trail=trail)
    if caught:
        return _bite(moved)
    if path and at != dive.target:
        return moved
    if dive.mood is Mood.RETURNING and at == dive.target:
        return replace(moved, mood=Mood.ASLEEP, target=None, events=(*moved.events, "sleeps"))
    return replace(moved, mood=Mood.SEARCHING, target=None)


def _bite(dive: Dive) -> Dive:
    hull = dive.hull - 1
    return replace(
        dive,
        hull=hull,
        mood=Mood.STUNNED,
        stunned=STUNNED_ROUNDS,
        target=None,
        outcome=Outcome.PLAYING if hull else Outcome.SUNK,
        events=(*dive.events, "bite"),
    )
