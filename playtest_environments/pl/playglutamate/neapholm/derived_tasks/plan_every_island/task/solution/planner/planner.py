"""Plays the island with many styles of one player, and prints every plan that is better than the last."""

from __future__ import annotations

import json
import random
import sys
import time

from keeper import Game, play, random_style, score, vary
from neapholm.engine import name_of
from neapholm.env import from_json

START = time.monotonic()
SECONDS = 7.0


def show(game: Game) -> None:
    print(json.dumps([job if at is None else f"{job} {name_of(at)}" for job, at in game.orders]), flush=True)


def main() -> None:
    island = from_json(json.loads(sys.stdin.readline()))
    rng = random.Random(1)
    style = random_style(island, rng)
    best = play(island, style)
    show(best)
    while time.monotonic() - START < SECONDS:
        trial = random_style(island, rng) if rng.random() < 0.5 else vary(style, rng)
        found = play(island, trial)
        if score(found) > score(best):
            best, style = found, trial
            show(best)


if __name__ == "__main__":
    main()
