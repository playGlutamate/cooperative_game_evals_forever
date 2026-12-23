"""Finds the daily levels: `uv run --with numpy python <this file> --days 400`. A year takes some minutes.

It flies a grid of launches through every candidate and keeps a level only if some, but few, of them win. The
result is `days.json`. Never change days that are past or already on the site: people compare results.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import count, islice
from pathlib import Path

import numpy as np

PAGE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in PAGE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(PAGE), str(PAGE.parent / "environment"), str(REPOSITORY)]

from daily import DAYS, level_of_seed  # noqa: E402
from perihelion.physics import DT, HEIGHT, MARGIN, MAX_SECONDS, WIDTH, Clockwork, End, Level, fly  # noqa: E402

ANGLES, POWERS = np.arange(0, 360, 2.0), np.arange(1, 85, 1.5)
# Winning launches among the 10,080 of the grid. The three levels of the game have 38, 19 and 8 by this count.
FEWEST, MOST = 5, 45
# A flight worth seeing bends this far in all, in degrees, and stays in the picture for most of it.
BEND, INSIDE = 330, 0.86
# The game's units in one pixel of an upright phone, 325 pixels across.
PIXEL = 900 / 325
# Of the 441 aims within 10 pixels of a win, so many have to win too, or it takes luck and not a steady thumb.
ROOM = 60


def sweep(level: Level) -> np.ndarray:
    """How many rings each launch of the grid threads."""
    angle, power = (g.ravel() for g in np.meshgrid(ANGLES, POWERS, indexing="ij"))
    return threads(level, angle, power).reshape(ANGLES.size, POWERS.size)


def drags_near(angle: float, power: float) -> tuple[np.ndarray, np.ndarray]:
    """The 441 aims within 10 pixels of this one on a phone, by the same rule as `dragPower` in game.js."""
    offsets = np.arange(-10, 11) * PIXEL
    reach = 20 + 600 * (power / 100) ** (1 / 1.6)
    x = reach * np.cos(np.radians(angle)) + offsets[:, None]
    y = reach * np.sin(np.radians(angle)) + offsets[None, :]
    far = np.hypot(x, y).ravel()
    powers = 100 * np.clip((far - 20) / 600, 0, 1) ** 1.6
    return np.degrees(np.arctan2(y, x)).ravel().round(1), powers.round(1)


def room(level: Level, angle: float, power: float) -> int:
    """How many of the 441 aims around this one win: how steady a thumb has to be."""
    return int((threads(level, *drags_near(angle, power)) == len(level.rings)).sum())


def threads(level: Level, angle: np.ndarray, power: np.ndarray) -> np.ndarray:
    """How many rings each launch threads before it hits something or is lost."""
    return rings_threaded(level, angle, power).sum(axis=0)


def rings_threaded(level: Level, angle: np.ndarray, power: np.ndarray) -> np.ndarray:
    """A row for each ring and a column for each launch: whether it threads that ring."""
    speed = 100 + 3 * power
    state = np.stack(
        [
            np.full(angle.size, level.start[0]),
            np.full(angle.size, level.start[1]),
            speed * np.cos(np.radians(angle)),
            -speed * np.sin(np.radians(angle)),
        ]
    )
    who = np.arange(angle.size)
    done = np.zeros((len(level.rings), angle.size), bool)
    clock = Clockwork(level.bodies)
    dt = 2 * DT

    def pull() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        ax = np.zeros(who.size)
        ay = np.zeros(who.size)
        hit = np.zeros(who.size, bool)
        for (bx, by), body in zip(clock.places(), level.bodies, strict=True):
            dx, dy = bx - state[0], by - state[1]
            square = dx * dx + dy * dy
            strength = body.mass / (square * np.sqrt(square))
            ax += dx * strength
            ay += dy * strength
            hit |= square <= body.radius**2
        return ax, ay, hit

    ax, ay, _ = pull()
    for _ in range(round(MAX_SECONDS / dt)):
        state[2] += dt / 2 * ax
        state[3] += dt / 2 * ay
        state[0] += dt * state[2]
        state[1] += dt * state[3]
        clock.tick()
        clock.tick()
        ax, ay, hit = pull()
        state[2] += dt / 2 * ax
        state[3] += dt / 2 * ay
        for i, ring in enumerate(level.rings):
            near = (state[0] - ring.x) ** 2 + (state[1] - ring.y) ** 2 <= ring.radius**2
            done[i, who[near & ~hit]] = True
        keep = ~hit & (np.abs(state[0] - WIDTH / 2) < WIDTH / 2 + MARGIN)
        keep &= np.abs(state[1] - HEIGHT / 2) < HEIGHT / 2 + MARGIN
        if not keep.all():
            state, who, ax, ay = state[:, keep], who[keep], ax[keep], ay[keep]
        if not who.size:
            break
    return done


def first_aim(level: Level, threaded: np.ndarray) -> tuple[float, float] | None:
    """An aim that threads one ring, and not close to a win. Checked with the game's own physics."""
    wins = np.argwhere(threaded == len(level.rings))
    found: list[tuple[float, float, float]] = []
    for i, j in np.argwhere(threaded == 1):
        turn = np.abs(wins[:, 0] - i)
        turn = np.minimum(turn, ANGLES.size - turn) * 2
        far = float(np.min(np.hypot(turn, (wins[:, 1] - j) * 1.5)))
        if far > 14:
            found.append((far, float(ANGLES[i]), float(POWERS[j])))
    for _, angle, power in sorted(found)[:40]:
        flight = fly(level, angle, power)
        if len(flight.rings) == 1 and flight.end is not End.CLEARED and flight.rings[0][1] < 4 / DT:
            return angle, power
    return None


def worth_seeing(path: tuple[tuple[float, float], ...]) -> bool:
    x, y = np.array(path).T
    heading = np.unwrap(np.arctan2(np.diff(y), np.diff(x)))
    inside = (x > 0) & (x < WIDTH) & (y > 0) & (y < HEIGHT)
    return bool(np.degrees(np.abs(np.diff(heading)).sum()) >= BEND and inside.mean() >= INSIDE)


def judge(seed: int) -> tuple[int, float, float, int, int] | None:
    made = level_of_seed(seed)
    if made is None:
        return None
    flight = fly(made.level, made.angle, made.power)
    if flight.end is not End.CLEARED or not worth_seeing(flight.path):
        return None
    if room(made.level, made.angle, made.power) < ROOM:
        return None
    threaded = sweep(made.level)
    wins = int((threaded == len(made.level.rings)).sum())
    first = first_aim(made.level, threaded) if FEWEST <= wins <= MOST else None
    return (seed, *first, wins, len(made.level.rings)) if first else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=400)
    parser.add_argument("--after", type=int, default=0, help="the first seed to try")
    parser.add_argument("--output", type=Path, default=DAYS)
    args = parser.parse_args()
    found: list[tuple[int, float, float, int, int]] = []
    seeds = count(args.after)
    with ProcessPoolExecutor() as pool:
        while len(found) < args.days:
            batch = list(islice(seeds, 256))
            found += [day for day in pool.map(judge, batch, chunksize=8) if day]
            print(f"{len(found)} of {args.days} days, at seed {batch[-1]}", flush=True)
    found = found[: args.days]
    lines = ",\n".join(json.dumps(day[:3]) for day in found)
    args.output.write_text(f"[\n{lines}\n]\n", encoding="utf-8")
    wins = sorted(day[3] for day in found)
    middle, tried = wins[len(wins) // 2], ANGLES.size * POWERS.size
    print(f"winning launches of {tried}: {wins[0]} to {wins[-1]}, median {middle}")


if __name__ == "__main__":
    main()
