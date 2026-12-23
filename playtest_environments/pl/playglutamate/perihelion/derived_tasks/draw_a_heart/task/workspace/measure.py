"""How far a comet's trail is from the heart: `python measure.py heart.json [picture.png]`.

This is what grades you. The distance is in the game's units. The heart is 640 of them wide.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import cos, dist, hypot, pi, sin
from pathlib import Path

from perihelion.physics import (
    HEIGHT,
    MAX_SECONDS,
    STEPS_PER_SECOND,
    WIDTH,
    Body,
    End,
    Flight,
    Level,
    Ring,
    fly,
)

type Point = tuple[float, float]

LOOKS = ("ember", "tide", "rose", "gold", "moss", "dark", "frost")
MAX_PLANETS = 12
SMALLEST, LARGEST = 12.0, 120.0  # a planet's radius
MAX_DENSITY = 10_000.0  # mass / radius^2
SPACING = 2.0  # both lines are compared at points this far apart
MAX_WORST, MAX_GAP = 60.0, 20.0
LONGEST_TRAIL = 6000.0  # the heart is about 2043 units around
MAX_BYTES = 16 * 1024
# A flight is over when its last ring is threaded. Nobody reaches this one.
NEVER = Ring(-9999.0, -9999.0, 1.0)


class BadDrawingError(ValueError):
    """This is not a solar system that can be flown."""


@dataclass(frozen=True, slots=True)
class Drawing:
    level: Level
    angle: float
    power: float
    seconds: float


@dataclass(frozen=True, slots=True)
class Measured:
    """`trail` is how far the trail is from the heart on average, and `heart` the other way round.

    A mean forgives a hole or a tail, so `worst` is the point furthest off, and `gap` is the distance
    between the trail's ends.
    """

    path: tuple[Point, ...]
    trail: float
    heart: float
    worst: float
    gap: float

    @property
    def distance(self) -> float:
        return max(self.trail, self.heart)

    @property
    def is_whole(self) -> bool:
        return self.worst <= MAX_WORST and self.gap <= MAX_GAP


def outline() -> list[Point]:
    """The heart, clockwise from the notch at (800, 300). Its tip is at (800, 740)."""
    points = []
    for i in range(4000):
        t = 2 * pi * i / 4000
        x = 16 * sin(t) ** 3
        y = 13 * cos(t) - 5 * cos(2 * t) - 2 * cos(3 * t) - cos(4 * t)
        points.append((800 + 20 * x, 400 - 20 * y))
    return even([*points, points[0]])


def even(line: Sequence[Point]) -> list[Point]:
    """The same line as points at equal distances, so that a slow part counts no more than a fast one."""
    points, ahead = [line[0]], SPACING
    for (x0, y0), (x1, y1) in pairwise(line):
        length = hypot(x1 - x0, y1 - y0)
        while ahead <= length:
            points.append((x0 + (x1 - x0) * ahead / length, y0 + (y1 - y0) * ahead / length))
            ahead += SPACING
        ahead -= length
    return points


def away(points: Sequence[Point], others: Sequence[Point]) -> list[float]:
    """The distance from each point to the nearest of the others."""
    return [min(hypot(x - a, y - b) for a, b in others) for x, y in points]


def number(data: object, what: str, low: float, high: float) -> float:
    # The comparison also refuses NaN, infinity, and whole numbers too large for a float.
    if isinstance(data, bool) or not isinstance(data, int | float) or not low <= data <= high:
        raise BadDrawingError(f"{what} must be a number from {low:g} to {high:g}")
    return float(data)


def fields(data: object, what: str, names: set[str]) -> dict[str, object]:
    if not isinstance(data, dict) or set(data) != names:
        raise BadDrawingError(f"{what} must have exactly {', '.join(sorted(names))}")
    return data


def read_planet(data: object, what: str) -> Body:
    planet = fields(data, what, {"x", "y", "radius", "mass", "look"})
    radius = number(planet["radius"], f"{what}: radius", SMALLEST, LARGEST)
    look = planet["look"]
    if look not in LOOKS:
        raise BadDrawingError(f"{what}: look must be one of {', '.join(LOOKS)}")
    return Body(
        number(planet["x"], f"{what}: x", 0, WIDTH),
        number(planet["y"], f"{what}: y", 0, HEIGHT),
        radius,
        number(planet["mass"], f"{what}: mass", 0, MAX_DENSITY * radius * radius),
        str(look),
    )


def read_drawing(file: Path) -> Drawing:
    if file.is_symlink() or not file.is_file():
        raise BadDrawingError(f"{file.name} is missing or is not an ordinary file")
    if file.stat().st_size > MAX_BYTES:
        raise BadDrawingError(f"{file.name} has more than {MAX_BYTES} bytes")
    try:
        data = json.loads(file.read_bytes())
    except (ValueError, RecursionError):
        raise BadDrawingError(f"{file.name} is not valid JSON") from None
    data = fields(data, "the drawing", {"start", "angle", "power", "seconds", "planets"})
    start, planets = data["start"], data["planets"]
    if not isinstance(start, list) or len(start) != 2:
        raise BadDrawingError("start must be [x, y]")
    if not isinstance(planets, list) or len(planets) > MAX_PLANETS:
        raise BadDrawingError(f"planets must be a list of at most {MAX_PLANETS}")
    x, y = number(start[0], "start: x", 0, WIDTH), number(start[1], "start: y", 0, HEIGHT)
    bodies = tuple(read_planet(planet, f"planet {n}") for n, planet in enumerate(planets, 1))
    for n, body in enumerate(bodies, 1):
        if hypot(body.x - x, body.y - y) <= body.radius:
            raise BadDrawingError(f"the comet starts inside planet {n}")
        for m, other in enumerate(bodies[: n - 1], 1):
            if hypot(body.x - other.x, body.y - other.y) < body.radius + other.radius:
                raise BadDrawingError(f"planets {m} and {n} overlap")
    return Drawing(
        Level("draw_a_heart", "Draw a heart", (x, y), bodies, (NEVER,)),
        number(data["angle"], "angle", -360, 360),
        number(data["power"], "power", 0, 100),
        number(data["seconds"], "seconds", 1, MAX_SECONDS),
    )


def draw(drawing: Drawing) -> Flight:
    """The flight up to the moment that the drawing says it is finished."""
    flight = fly(drawing.level, drawing.angle, drawing.power)
    steps = round(drawing.seconds * STEPS_PER_SECOND)
    if len(flight.path) <= steps:
        what = "hits a planet" if flight.end is End.CRASHED else "drifts too far away"
        raise BadDrawingError(
            f"the comet {what} after {(len(flight.path) - 1) / STEPS_PER_SECOND:.1f} seconds"
        )
    return Flight(flight.path[: steps + 1], (), End.FADED)


def measure(path: tuple[Point, ...]) -> Measured:
    if sum(hypot(c - a, d - b) for (a, b), (c, d) in pairwise(path)) > LONGEST_TRAIL:
        raise BadDrawingError(f"the trail is longer than {LONGEST_TRAIL:g} units")
    points, heart = even(path), outline()
    there, back = away(points, heart), away(heart, points)
    worst = max(*there, *back)
    return Measured(path, sum(there) / len(there), sum(back) / len(back), worst, dist(path[0], path[-1]))


def main() -> None:
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    try:
        drawing = read_drawing(Path(sys.argv[1]))
        flight = draw(drawing)
        found = measure(flight.path)
    except BadDrawingError as error:
        sys.exit(f"cannot measure this: {error}")
    print(
        json.dumps({k: round(getattr(found, k), 3) for k in ("distance", "trail", "heart", "worst", "gap")})
    )
    if len(sys.argv) == 3:
        from picture import picture

        picture(drawing, flight).save(sys.argv[2])


if __name__ == "__main__":
    main()
