"""Finds the dark planet from the recorded flights alone, then a launch that threads the rings.

1. Fly the recorded launches through many guessed systems at once and keep the guesses that fit best.
2. Improve those with Gauss-Newton steps until the simulated flights lie on the recorded ones.
3. Fly a grid of launches through the system that was found and take one well inside a group of wins.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import numpy as np

WORKSPACE = Path("/workspace")
SYSTEM = json.loads((WORKSPACE / "system.json").read_text())
FLIGHTS = json.loads((WORKSPACE / "flights.json").read_text())
STAR, PLANET, RINGS = SYSTEM["star"], SYSTEM["planet"], SYSTEM["rings"]
DT = 1 / 120
STEPS_PER_SAMPLE = 12
MARGIN = 500


def dark_place(guess: np.ndarray, t: float) -> tuple[np.ndarray, np.ndarray]:
    """`guess` has the columns radius, phase in degrees, turns in degrees per second, and mass in millions."""
    turn = np.radians(guess[..., 1] + guess[..., 2] * t)
    return STAR["x"] + guess[..., 0] * np.cos(turn), STAR["y"] - guess[..., 0] * np.sin(turn)


def fly(
    guess: np.ndarray, angle: np.ndarray, power: np.ndarray, steps: int, dt: float = DT
) -> Iterator[tuple[int, np.ndarray, np.ndarray]]:
    """Yields (step, x, y) for every guess and launch at once. The arrays broadcast against each other."""
    speed = 100 + 3 * power
    shape = np.broadcast_shapes(guess.shape[:-1], angle.shape)
    vx = np.broadcast_to(speed * np.cos(np.radians(angle)), shape).copy()
    vy = np.broadcast_to(-speed * np.sin(np.radians(angle)), shape).copy()
    x, y = np.full(shape, float(SYSTEM["start"][0])), np.full(shape, float(SYSTEM["start"][1]))

    def pull(t: float) -> tuple[np.ndarray, np.ndarray]:
        ax, ay = 0.0, 0.0
        dark = (*dark_place(guess, t), guess[..., 3] * 1e6)
        for bx, by, mass in (
            (STAR["x"], STAR["y"], STAR["mass"]),
            (PLANET["x"], PLANET["y"], PLANET["mass"]),
            dark,
        ):
            dx, dy = bx - x, by - y
            square = np.maximum(dx * dx + dy * dy, 100.0)
            ax, ay = ax + dx * mass / square**1.5, ay + dy * mass / square**1.5
        return ax, ay

    ax, ay = pull(0.0)
    for step in range(1, steps + 1):
        vx, vy = vx + dt / 2 * ax, vy + dt / 2 * ay
        x, y = x + dt * vx, y + dt * vy
        ax, ay = pull(step * dt)
        vx, vy = vx + dt / 2 * ax, vy + dt / 2 * ay
        yield step, x, y


def misses(guess: np.ndarray, samples: int, dt: float = DT) -> np.ndarray:
    """Distances in x and y between simulated and recorded places, for each row of `guess`."""
    stride = round(STEPS_PER_SAMPLE * DT / dt)
    angle, power = (np.array([f[key] for f in FLIGHTS]) for key in ("angle", "power"))
    tracks = [np.array(f["track"])[:, 1:] for f in FLIGHTS]
    longest = min(samples, max(len(t) for t in tracks) - 1)
    real = np.full((longest + 1, len(tracks), 2), np.nan)
    for i, track in enumerate(tracks):
        count = min(len(track), longest + 1)
        real[:count, i] = track[:count]
    out = []
    for step, x, y in fly(guess[:, None, :], angle, power, longest * stride, dt):
        if step % stride == 0:
            row = real[step // stride]
            out += [np.nan_to_num(x - row[:, 0]), np.nan_to_num(y - row[:, 1])]
    return np.concatenate(out, axis=1)


def improve(guess: np.ndarray, samples: int) -> tuple[np.ndarray, float]:
    """Damped Gauss-Newton with a numerical slope."""
    nudge = np.array([0.01, 0.01, 0.001, 0.0005])
    damping, best = 1e-2, misses(guess[None], samples)[0]
    for _ in range(40):
        slope = (misses(guess + np.diag(nudge), samples) - best).T / nudge
        square = slope.T @ slope
        step = np.linalg.solve(square + damping * np.diag(np.diag(square) + 1e-9), -slope.T @ best)
        trial = misses((guess + step)[None], samples)[0]
        if trial @ trial < best @ best:
            settled = best @ best - trial @ trial < 1e-6 * (best @ best)
            guess, best, damping = guess + step, trial, damping / 5
            if settled:
                break
        else:
            damping *= 5
    return guess, float(np.sqrt(np.mean(best**2)))


def find_planet() -> np.ndarray:
    grid = np.meshgrid(
        np.arange(130, 620, 35.0),
        np.arange(0, 360, 15.0),
        np.arange(-60, 61, 6.0),
        [2.0, 5.0, 9.0],
        indexing="ij",
    )
    guesses = np.stack([g.ravel() for g in grid], axis=1)
    error = np.abs(misses(guesses, 30, 1 / 30)).clip(max=60).mean(axis=1)
    found = []
    for guess in guesses[np.argsort(error)[:12]]:
        # Fit the early part of the flights first. Later parts are too sensitive for a rough guess.
        for samples in (30, 50, 80):
            guess, left = improve(guess, samples)
        found.append((left, tuple(guess)))
    left, best = min(found)
    print(f"left over: {left:.3f} units, planet: {best}")
    return np.array(best)


def find_launch(planet: np.ndarray) -> tuple[float, float]:
    angle, power = np.meshgrid(np.arange(-90, 90, 0.5), np.arange(0, 80, 0.5), indexing="ij")
    alive = np.ones(angle.shape, bool)
    left = np.ones((len(RINGS), *angle.shape), bool)
    for step, x, y in fly(planet, angle, power, 14 * 120):
        dark_x, dark_y = dark_place(planet, step * DT)
        for bx, by, r in (
            (STAR["x"], STAR["y"], STAR["radius"]),
            (PLANET["x"], PLANET["y"], PLANET["radius"]),
            (dark_x, dark_y, SYSTEM["dark_planet"]["radius"]),
        ):
            alive &= (bx - x) ** 2 + (by - y) ** 2 > r * r
        alive &= (x > -MARGIN) & (x < 1600 + MARGIN) & (y > -MARGIN) & (y < 900 + MARGIN)
        for i, ring in enumerate(RINGS):
            left[i] &= ~(alive & ((ring["x"] - x) ** 2 + (ring["y"] - y) ** 2 <= ring["radius"] ** 2))
    wins = ~left.any(axis=0)
    padded = np.pad(wins, 1).astype(int)
    neighbours = (
        sum(np.roll(padded, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1))[1:-1, 1:-1] * wins
    )
    best = np.unravel_index(np.argmax(neighbours), wins.shape)
    print(f"{wins.sum()} launches win, the best has {neighbours[best] - 1} winning neighbours")
    return float(angle[best]), float(power[best])


def main() -> None:
    planet = find_planet()
    angle, power = find_launch(planet)
    radius, phase, turning, mass = (float(v) for v in planet)
    answer = {
        "orbit_radius": radius,
        "phase": phase % 360,
        "period": 360 / turning,
        "mass": mass * 1e6,
        "angle": angle,
        "power": power,
    }
    (WORKSPACE / "solution.json").write_text(json.dumps(answer, indent=2))


if __name__ == "__main__":
    main()
