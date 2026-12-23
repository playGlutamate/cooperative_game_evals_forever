"""Make the agent's files from the real level: `uv run python <this file>`.

`--check` only compares the data.
`--gif FILE` films two comets that the dark planet catches, without showing it.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

TASK = Path(__file__).resolve().parents[1] / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
REPOSITORY = next(p for p in ENVIRONMENT.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(ENVIRONMENT), str(REPOSITORY)]

from perihelion.physics import STEPS_PER_SECOND, Flight, Level, Ring, fly, load_level  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402

LEVEL = TASK / "verifier" / "dark_planet.json"
WORKSPACE = TASK / "workspace"
LAUNCHES = ((8.0, 45.0), (-58.0, 15.0), (85.0, 15.0), (-69.0, 15.0), (-14.0, 45.0), (74.0, 45.0))
FILMED = ((-69.0, 30.0), (-12.0, 30.0))
FILM_SECONDS = 14
SAMPLES_PER_SECOND = 10
SECONDS = 8


def recorded() -> tuple[Level, list[Flight]]:
    """Flights through the real system, with the rings out of the way so that none ends early."""
    level = load_level(LEVEL)
    empty = replace(level, rings=(Ring(-9999, -9999, 1),))
    flights = [fly(empty, angle, power) for angle, power in LAUNCHES]
    last = SECONDS * STEPS_PER_SECOND
    return level, [replace(f, path=f.path[: last + 1]) for f in flights]


def system_json(level: Level) -> str:
    star, planet = level.bodies[:2]
    data = {
        "start": list(level.start),
        "star": {"x": star.x, "y": star.y, "radius": star.radius, "mass": star.mass},
        "planet": {"x": planet.x, "y": planet.y, "radius": planet.radius, "mass": planet.mass},
        "dark_planet": {"radius": level.bodies[2].radius, "mass": None, "orbit": None},
        "rings": [{"x": r.x, "y": r.y, "radius": r.radius} for r in level.rings],
    }
    return json.dumps(data, indent=2) + "\n"


def flights_json(flights: list[Flight]) -> str:
    stride = STEPS_PER_SECOND // SAMPLES_PER_SECOND
    data = [
        {
            "angle": angle,
            "power": power,
            "track": [
                [round(i / STEPS_PER_SECOND, 1), *(round(v, 1) for v in f.path[i])]
                for i in range(0, len(f.path), stride)
            ],
        }
        for (angle, power), f in zip(LAUNCHES, flights, strict=True)
    ]
    return "[\n" + ",\n".join(json.dumps(item) for item in data) + "\n]\n"


def picture(level: Level, flights: list[Flight]) -> Image.Image:
    from perihelion.render import scene

    visible = replace(level, bodies=level.bodies[:2])
    # `scene` draws only the last flight brightly, so blend one picture per flight.
    shots = [scene(visible, [f]) for f in flights]
    lit = shots[0]
    for shot in shots[1:]:
        lit = ImageChops.lighter(lit, shot)
    return lit.resize((1280, 720), Image.Resampling.LANCZOS)


def film(path: Path, level: Level) -> None:
    from perihelion.film import STEPS_PER_FRAME, save_gif
    from perihelion.render import scene

    visible = replace(level, bodies=level.bodies[:2])
    pictures, ends = [], []
    for angle, power in FILMED:
        flight = fly(level, angle, power)
        steps = range(0, min(len(flight.path), FILM_SECONDS * STEPS_PER_SECOND), STEPS_PER_FRAME)
        for step in steps:
            shot = scene(visible, [flight], step)
            pictures.append(shot.resize((640, 360), Image.Resampling.LANCZOS))
            ends.append(step == steps[-1])
    save_gif(path, pictures, ends, visible.bodies)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--gif", type=Path, metavar="FILE")
    args = parser.parse_args()
    level, flights = recorded()
    if args.gif:
        film(args.gif, level)
        return
    files = {"system.json": system_json(level), "flights.json": flights_json(flights)}
    if args.check:
        stale = [
            name for name, text in files.items() if (WORKSPACE / name).read_text(encoding="utf-8") != text
        ]
        sys.exit(f"out of date: {', '.join(stale)}" if stale else 0)
    for name, text in files.items():
        (WORKSPACE / name).write_text(text, encoding="utf-8")
    picture(level, flights).save(WORKSPACE / "flights.png")


if __name__ == "__main__":
    main()
