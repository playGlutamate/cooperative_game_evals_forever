"""One level for everybody on each date, made from the date alone.

`days.json` lists one seed per day, in order, and `level_of_seed` builds the same solar system from a seed on
every machine. `find_days.py` chose the seeds: it tried thousands of launches at each level and kept those
that can be won, but not by accident.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from math import hypot
from pathlib import Path

from perihelion.physics import HEIGHT, STEPS_PER_SECOND, WIDTH, Body, Flight, Level, Orbit, Ring, fly

DAYS = Path(__file__).resolve().parent / "days.json"
FIRST_DAY = date(2026, 12, 23)
LOOKS = ("ember", "tide", "rose", "gold", "moss", "frost")
NEVER = Ring(-9999.0, -9999.0, 1.0)
RING_RADIUS = 48.0


@dataclass(frozen=True, slots=True)
class Made:
    """A level, and the launch that its rings were laid along, which therefore wins it."""

    level: Level
    angle: float
    power: float


@dataclass(frozen=True, slots=True)
class Day:
    """`first` is where the aim starts: it threads one ring and is far from any win. `win` wins."""

    number: int
    level: Level
    first: tuple[float, float]
    win: tuple[float, float]


class Dice:
    """Only `random()` is used, because Python promises that it never changes for a seed."""

    def __init__(self, seed: int) -> None:
        self._random = random.Random(seed)

    def between(self, low: float, high: float) -> float:
        return low + (high - low) * self._random.random()

    def whole(self, low: float, high: float) -> float:
        return float(round(self.between(low, high)))

    def below(self, count: int) -> int:
        return int(self._random.random() * count)


def _system(dice: Dice) -> tuple[tuple[float, float], tuple[Body, ...]] | None:
    start = (dice.whole(90, 210), dice.whole(190, 700))
    looks = list(LOOKS)

    def look() -> str:
        return looks.pop(dice.below(len(looks)))

    def planet(low: float, high: float, x: tuple[float, float]) -> Body:
        radius = dice.whole(low, high)
        # Heavier for its size than less, as in the three levels of the game.
        mass = round(radius * radius * dice.between(2300, 3600) / 1e4) * 1e4
        return Body(dice.whole(*x), dice.whole(230, 670), radius, mass, look())

    bodies = [planet(58, 84, (560, 1000))]
    if dice.below(3):
        bodies.append(planet(44, 68, (1050, 1400)))
    if dice.below(2) or len(bodies) == 1:
        star = bodies[0]
        orbit = Orbit(
            star.x,
            star.y,
            dice.whole(star.radius + 110, 300),
            dice.whole(0, 359),
            dice.whole(8, 15) * (1 if dice.below(2) else -1),
        )
        radius = dice.whole(26, 34)
        bodies.append(Body(0.0, 0.0, radius, round(radius * radius * 3600 / 1e4) * 1e4, look(), orbit))
    for i, a in enumerate(bodies):
        if a.orbit:
            continue
        if hypot(a.x - start[0], a.y - start[1]) < a.radius + 260:
            return None
        for b in bodies[:i]:
            if hypot(a.x - b.x, a.y - b.y) < a.radius + b.radius + 170:
                return None
    return start, tuple(bodies)


def _can_hold_a_ring(x: float, y: float, bodies: tuple[Body, ...], start: tuple[float, float]) -> bool:
    """In the picture, clear of the page's words and buttons, and off the planets and the start."""
    room = RING_RADIUS + 24
    if not (room < x < WIDTH - room and room < y < HEIGHT - room):
        return False
    if (x < 480 and y < 150 + room) or (x < 700 and y > 740 - room) or (x > 1270 and y > 780 - room):
        return False
    if hypot(x - start[0], y - start[1]) < 200:
        return False
    return all(b.orbit or hypot(x - b.x, y - b.y) > b.radius + RING_RADIUS + 12 for b in bodies)


def rings_along(path: tuple[tuple[float, float], ...], wanted: int, level: Level) -> tuple[Ring, ...]:
    """Spread along the flight, in places that can hold one, never near each other."""
    rings: list[Ring] = []
    last = len(path) - 1
    for i in range(wanted):
        # Look forwards from an even share of the flight until there is room.
        for step in range(round(last * (i + 0.8) / wanted), last, 12):
            x, y = (float(round(v)) for v in path[step])
            if _can_hold_a_ring(x, y, level.bodies, level.start) and all(
                hypot(x - r.x, y - r.y) > 230 for r in rings
            ):
                rings.append(Ring(x, y, RING_RADIUS))
                break
    return tuple(rings)


def level_of_seed(seed: int) -> Made | None:
    """None if this seed gives no level worth a look."""
    dice = Dice(seed)
    system = _system(dice)
    if system is None:
        return None
    start, bodies = system
    title = [b.look.capitalize() for b in bodies]
    name = title[0] if len(title) == 1 else f"{', '.join(title[:-1])} and {title[-1]}"
    empty = Level("daily", name, start, bodies, (NEVER,))
    angle, power = round(dice.between(-75, 75), 1) % 360.0, round(dice.between(4, 62), 1)
    wanted = 3 + dice.below(3)
    seconds = dice.whole(9, 16)
    path = fly(empty, angle, power).path[: round(seconds * STEPS_PER_SECOND) + 1]
    if len(path) <= seconds * STEPS_PER_SECOND:
        return None
    rings = rings_along(path, wanted, empty)
    if len(rings) < 3:
        return None
    return Made(Level("daily", name, start, bodies, rings), angle, power)


@lru_cache(maxsize=1)
def _days() -> tuple[tuple[int, float, float], ...]:
    return tuple((int(s), float(a), float(p)) for s, a, p in json.loads(DAYS.read_text(encoding="utf-8")))


def number_of(when: date) -> int:
    """1 on the first day. After the last seed the list starts again."""
    number = (when - FIRST_DAY).days + 1
    if number < 1:
        raise ValueError(f"the first daily level was on {FIRST_DAY.isoformat()}")
    return number


@lru_cache(maxsize=4)
def day(when: date) -> Day:
    number = number_of(when)
    seed, angle, power = _days()[(number - 1) % len(_days())]
    made = level_of_seed(seed)
    if made is None:
        raise ValueError(f"seed {seed} gives no level")
    return Day(number, made.level, (angle, power), (made.angle, made.power))


def fly_day(when: date, angle: float, power: float) -> Flight:
    return fly(day(when).level, angle, power)
