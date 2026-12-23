"""How a comet falls, with the same numbers on every machine.

Only + - * / and square roots are used, because IEEE 754 fixes those exactly. `math.sin` and `math.cos` can
differ in the last digit between systems, and a close pass around a planet can turn that digit into another
flight, so directions come from `unit_vector` instead.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum
from math import sqrt
from pathlib import Path

from interfaces.serialization import JsonObject

WIDTH, HEIGHT = 1600.0, 900.0
# A comet may leave the picture and fall back in. Further out than this it is lost.
MARGIN = 500.0
STEPS_PER_SECOND = 120
DT = 1.0 / STEPS_PER_SECOND
MAX_SECONDS = 24
MAX_STEPS = MAX_SECONDS * STEPS_PER_SECOND
# Launch speed, in units per second, at power 0 and at power 100.
MIN_SPEED, MAX_SPEED = 100.0, 400.0
PI = 3.141592653589793


def unit_vector(degrees: float) -> tuple[float, float]:
    """(cos, sin) by Taylor series after folding the angle into -45 to 45 degrees."""
    quarter_turns = round(degrees / 90.0)
    x = (degrees - 90.0 * quarter_turns) * PI / 180.0
    square = x * x
    cos = sin = 0.0
    for k in range(10, -1, -1):
        cos = 1.0 - cos * square / ((2 * k + 1) * (2 * k + 2))
        sin = 1.0 - sin * square / ((2 * k + 2) * (2 * k + 3))
    sin *= x
    match quarter_turns % 4:
        case 0:
            return cos, sin
        case 1:
            return -sin, cos
        case 2:
            return -cos, -sin
        case _:
            return sin, -cos


@dataclass(frozen=True, slots=True)
class Orbit:
    """A circle that a moon follows on rails. A negative period runs clockwise."""

    x: float
    y: float
    radius: float
    phase: float
    period: float


@dataclass(frozen=True, slots=True)
class Body:
    """A planet. `mass` already includes the gravitational constant: the pull at distance d is mass / d^2."""

    x: float
    y: float
    radius: float
    mass: float
    look: str
    orbit: Orbit | None = None


@dataclass(frozen=True, slots=True)
class Ring:
    x: float
    y: float
    radius: float


@dataclass(frozen=True, slots=True)
class Level:
    name: str
    title: str
    start: tuple[float, float]
    bodies: tuple[Body, ...]
    rings: tuple[Ring, ...]


class End(StrEnum):
    CLEARED = "cleared"
    CRASHED = "crashed"
    LOST = "lost"
    FADED = "faded"


@dataclass(frozen=True, slots=True)
class Flight:
    """`path` has the comet's place at every step. `rings` has (ring number, step) in the order threaded."""

    path: tuple[tuple[float, float], ...]
    rings: tuple[tuple[int, int], ...]
    end: End
    hit: int | None = None


def load_level(path: Path) -> Level:
    data: JsonObject = json.loads(path.read_text(encoding="utf-8"))
    bodies = []
    for item in data["bodies"]:
        orbit = Orbit(**{k: float(v) for k, v in item["orbit"].items()}) if "orbit" in item else None
        x, y = (0.0, 0.0) if orbit else (float(item["x"]), float(item["y"]))
        bodies.append(Body(x, y, float(item["radius"]), float(item["mass"]), str(item["look"]), orbit))
    rings = tuple(Ring(*(float(v) for v in ring)) for ring in data["rings"])
    x, y = data["start"]
    return Level(path.stem, str(data["title"]), (float(x), float(y)), tuple(bodies), rings)


class Clockwork:
    """Where every body is, one step at a time."""

    def __init__(self, bodies: tuple[Body, ...]) -> None:
        self._bodies = bodies
        self._arms = [unit_vector(b.orbit.phase) if b.orbit else (0.0, 0.0) for b in bodies]
        self._turns = [unit_vector(360.0 * DT / b.orbit.period) if b.orbit else (1.0, 0.0) for b in bodies]

    def places(self) -> list[tuple[float, float]]:
        return [
            (b.orbit.x + b.orbit.radius * c, b.orbit.y - b.orbit.radius * s) if b.orbit else (b.x, b.y)
            for b, (c, s) in zip(self._bodies, self._arms, strict=True)
        ]

    def tick(self) -> None:
        self._arms = [
            (c * tc - s * ts, s * tc + c * ts)
            for (c, s), (tc, ts) in zip(self._arms, self._turns, strict=True)
        ]


def places_at(bodies: tuple[Body, ...], step: int) -> list[tuple[float, float]]:
    clock = Clockwork(bodies)
    for _ in range(step):
        clock.tick()
    return clock.places()


def launch_velocity(angle: float, power: float) -> tuple[float, float]:
    """Angles turn anticlockwise from the right, as on paper, while y grows downwards, as on a screen."""
    speed = MIN_SPEED + (MAX_SPEED - MIN_SPEED) * power / 100.0
    cos, sin = unit_vector(angle)
    return speed * cos, -speed * sin


def _pull(
    x: float, y: float, places: list[tuple[float, float]], bodies: tuple[Body, ...]
) -> tuple[float, float]:
    ax = ay = 0.0
    for (bx, by), body in zip(places, bodies, strict=True):
        dx, dy = bx - x, by - y
        square = dx * dx + dy * dy
        strength = body.mass / (square * sqrt(square))
        ax += dx * strength
        ay += dy * strength
    return ax, ay


def fly(level: Level, angle: float, power: float) -> Flight:
    """Velocity Verlet: half a kick, a drift, half a kick. Stops at a crash or when all rings are done."""
    bodies = level.bodies
    clock = Clockwork(bodies)
    x, y = level.start
    vx, vy = launch_velocity(angle, power)
    ax, ay = _pull(x, y, clock.places(), bodies)
    path = [(x, y)]
    threaded: list[tuple[int, int]] = []
    waiting = dict(enumerate(level.rings))
    for step in range(1, MAX_STEPS + 1):
        vx += 0.5 * DT * ax
        vy += 0.5 * DT * ay
        x += DT * vx
        y += DT * vy
        clock.tick()
        places = clock.places()
        path.append((x, y))
        for number, ((bx, by), body) in enumerate(zip(places, bodies, strict=True)):
            if (bx - x) * (bx - x) + (by - y) * (by - y) <= body.radius * body.radius:
                return Flight(tuple(path), tuple(threaded), End.CRASHED, number)
        for number, ring in list(waiting.items()):
            if (ring.x - x) * (ring.x - x) + (ring.y - y) * (ring.y - y) <= ring.radius * ring.radius:
                threaded.append((number, step))
                del waiting[number]
        if not waiting:
            return Flight(tuple(path), tuple(threaded), End.CLEARED)
        if not (-MARGIN <= x <= WIDTH + MARGIN and -MARGIN <= y <= HEIGHT + MARGIN):
            return Flight(tuple(path), tuple(threaded), End.LOST)
        ax, ay = _pull(x, y, places, bodies)
        vx += 0.5 * DT * ax
        vy += 0.5 * DT * ay
    return Flight(tuple(path), tuple(threaded), End.FADED)
