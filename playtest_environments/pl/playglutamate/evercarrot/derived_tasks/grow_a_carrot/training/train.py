"""Teaches a net to grow the carrot, keep it and heal it: `python train.py --minutes 60 --out net.json`.

Numpy only, on one core. In each round eight fields live 32 to 48 steps, and every number of the net moves a
little to where their error is smaller. The slopes are worked out by hand, backwards through all the steps.

The net learns what the fields show it. They come from a pool of 128 that keeps what became of them, so it
learns to stay, and four of the eight are bitten first, so it learns to heal. `--without` leaves one of these
out.

The way to do this is from "Growing Neural Cellular Automata" by Mordvintsev, Randazzo, Niklasson and Levin,
https://distill.pub/2020/growing-ca/. The code, the picture and the rule in whole numbers are our own.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np

GAME = next(p for p in Path(__file__).resolve().parents if (p / "environment").is_dir())
sys.path.insert(0, str(GAME / "environment"))

from evercarrot import field as world  # noqa: E402
from evercarrot.field import CHANNELS, HIDDEN, SIZE  # noqa: E402
from evercarrot.picture import carrot, error  # noqa: E402

type Array = Any

BATCH, POOL, BITTEN = 8, 128, 4
RATE = 2e-3
WANTED = carrot().astype(np.float32)


def rolled(x: Array, down: int, right: int) -> Array:
    return np.roll(x, (-down, -right), (1, 2))


def across(x: Array) -> Array:
    d = rolled(x, 0, 1) - rolled(x, 0, -1)
    return (2 * d + rolled(d, 1, 0) + rolled(d, -1, 0)) / 8


def downward(x: Array) -> Array:
    d = rolled(x, 1, 0) - rolled(x, -1, 0)
    return (2 * d + rolled(d, 0, 1) + rolled(d, 0, -1)) / 8


def alive(x: Array) -> Array:
    solid = x[..., 3] > 0.1
    near = np.zeros_like(solid)
    for down in (-1, 0, 1):
        for right in (-1, 0, 1):
            near |= np.roll(solid, (down, right), (1, 2))
    return near[..., None]


def forward(parts: list[Array], x: Array, rng: Array, steps: int) -> tuple[Array, list[tuple[Array, ...]]]:
    """The rule of `evercarrot/field.py`, on many fields and without rounding. Remembers what it did."""
    feel, bias, change = parts
    done = []
    for _ in range(steps):
        sensed = np.concatenate([x, across(x), downward(x)], -1)
        hidden = sensed @ feel + bias
        on = hidden > 0
        hidden = hidden * on
        lives = alive(x)
        acts = lives & (rng.random(x.shape[:3]) < 0.5)[..., None]
        after = x + (hidden @ change) * acts
        lives = lives & alive(after)
        done.append((sensed, hidden, on, acts, lives))
        x = (after * lives).astype(np.float32)
    return x, done


def slopes(parts: list[Array], x: Array, rng: Array, steps: int) -> tuple[Array, Array, list[Array]]:
    """The fields afterwards, the error of each, and how the error changes with every number of the net."""
    feel, _, change = parts
    x, done = forward(parts, x, rng, steps)
    off = x[..., :4] - WANTED
    errors = (off**2).mean((1, 2, 3))
    back = np.zeros_like(x)
    back[..., :4] = 2 * off / (SIZE * SIZE * 4 * len(x))
    back += 0.2 * (x - np.clip(x, -2, 2)) / x.size  # numbers in a cell should not run away
    found = [np.zeros_like(part) for part in parts]
    for sensed, hidden, on, acts, lives in reversed(done):
        back = back * lives
        acted = back * acts
        found[2] += hidden.reshape(-1, HIDDEN).T @ acted.reshape(-1, CHANNELS)
        inner = (acted @ change.T) * on
        found[0] += sensed.reshape(-1, 3 * CHANNELS).T @ inner.reshape(-1, HIDDEN)
        found[1] += inner.sum((0, 1, 2))
        own, right, down = np.split(inner @ feel.T, 3, -1)
        back = back + own - across(right) - downward(down)
    return x, errors, found


def seeds(many: int) -> Array:
    x = np.zeros((many, SIZE, SIZE, CHANNELS), np.float32)
    x[:, SIZE // 2, SIZE // 2, 3:] = 1
    return x


def bitten(x: Array, rng: Array) -> Array:
    """A round piece out of each field, or everything on one side of a line."""
    rows, columns = np.mgrid[:SIZE, :SIZE]
    x = x.copy()
    for one in x:
        y, z = rng.uniform(6, 18, 2)
        if rng.random() < 0.3:
            angle = rng.uniform(0, 2 * np.pi)
            gone = (rows - y) * np.sin(angle) + (columns - z) * np.cos(angle) > 0
        else:
            gone = (rows - y) ** 2 + (columns - z) ** 2 < rng.uniform(3, 6) ** 2
        one[gone] = 0
    return x


def measure(numbers: list[float], many: int = 8) -> dict[str, float]:
    """By the real rule, on chances and bites of this file's own."""
    rule, rng = world.net(numbers), np.random.default_rng(12345)
    grown, stayed, healed = [], [], []
    for seed in range(many):
        x = world.one_cell()
        for step in range(300):
            if step == 64:
                grown.append(error(world.colours(x)))
            x = world.grow(x, rule, seed, step)
        stayed.append(error(world.colours(x)))
        x = world.bite(x, int(rng.integers(6, 18)), int(rng.integers(6, 18)), float(rng.uniform(4, 6)))
        for step in range(300, 400):
            x = world.grow(x, rule, seed, step)
        healed.append(error(world.colours(x)))
    return {
        "grown": round(float(np.mean(grown)), 5),
        "stayed": round(float(np.mean(stayed)), 5),
        "healed": round(float(np.mean(healed)), 5),
        "healed_worst": round(max(healed), 5),
    }


class Training:
    """A net, the fields it practises on, and one small improvement after the other."""

    def __init__(self, seed: int, without: str = "nothing") -> None:
        self.rng, self.without = np.random.default_rng(seed), without
        self.parts = [
            self.rng.normal(0, 0.7 * np.sqrt(2 / (3 * CHANNELS)), (3 * CHANNELS, HIDDEN)).astype(np.float32),
            np.zeros(HIDDEN, np.float32),
            np.zeros((HIDDEN, CHANNELS), np.float32),  # all 0: at first nothing changes
        ]
        self.mean, self.spread = ([np.zeros_like(p) for p in self.parts] for _ in range(2))
        self.pool, self.rounds = seeds(POOL), 0

    def fields(self) -> tuple[Array | None, Array]:
        """Eight fields to practise on, one of them a single cell, and where they lie in the pool."""
        if self.without == "pool":
            return None, seeds(BATCH)
        chosen = self.rng.choice(POOL, BATCH, replace=False)
        chosen = chosen[np.argsort(-((self.pool[chosen][..., :4] - WANTED) ** 2).mean((1, 2, 3)))]
        x = self.pool[chosen]
        x[0] = seeds(1)[0]  # the worst one makes room for it
        if self.without != "bites":
            x[-BITTEN:] = bitten(x[-BITTEN:], self.rng)
        return chosen, x

    def improve(self, rate: float) -> None:
        chosen, x = self.fields()
        x, _, found = slopes(self.parts, x, self.rng, int(self.rng.integers(32, 49)))
        if chosen is not None:
            self.pool[chosen] = x
        self.rounds += 1
        for part, slope, m, v in zip(self.parts, found, self.mean, self.spread, strict=True):
            slope = slope / (np.linalg.norm(slope) + 1e-8)
            m += 0.1 * (slope - m)
            v += 0.001 * (slope**2 - v)
            part -= rate * (m / (1 - 0.9**self.rounds)) / (np.sqrt(v / (1 - 0.999**self.rounds)) + 1e-8)

    def numbers(self) -> list[float]:
        return [round(float(v), 5) for part in self.parts for v in part.ravel()]


def rate(done: float) -> float:
    """Large steps at first, smaller ones from 60 % of the way on, and very small ones at the end."""
    return RATE * (1 if done < 0.6 else 0.3 if done < 0.85 else 0.1)


def train(seed: int, minutes: float, out: Path, without: str, looks: int) -> None:
    training, began, next_look = Training(seed, without), time.monotonic(), minutes / looks
    log = out.with_suffix(".jsonl")
    log.write_text("", encoding="utf-8")
    while True:
        spent = (time.monotonic() - began) / 60
        if spent >= next_look or spent >= minutes:
            numbers = training.numbers()
            row = {"minutes": round(spent, 1), "rounds": training.rounds, **measure(numbers)}
            print(json.dumps(row), flush=True)
            with log.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row) + "\n")
            out.write_text(json.dumps(numbers), encoding="utf-8")
            next_look += minutes / looks
            if spent >= minutes:
                return
        training.improve(rate(spent / minutes))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--minutes", type=float, default=60)
    parser.add_argument("--out", type=Path, default=Path("net.local.json"))
    parser.add_argument("--without", choices=("nothing", "pool", "bites"), default="nothing")
    parser.add_argument("--looks", type=int, default=20)
    args = parser.parse_args()
    train(args.seed, args.minutes, args.out, args.without, args.looks)


if __name__ == "__main__":
    main()
