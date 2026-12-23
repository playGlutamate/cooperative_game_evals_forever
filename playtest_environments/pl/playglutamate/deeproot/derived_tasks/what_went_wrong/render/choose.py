"""Choose seven moments of each run, so that no single thing in the pictures gives the order away.

The dial alone must mislead, because the days overlap. The bag alone must leave the order open. Together they
must allow one order only. All of this is judged by what the game says, before any picture is drawn.
"""

from __future__ import annotations

import itertools
import random
from typing import Any

import numpy as np

LETTERS = "ABCDEFG"
WRONG = 4  # pairs of pictures that the dial alone puts the wrong way round, at least
DAY = 2  # what one more day costs: the shorter story is the likelier one
DAYS = 4  # no run is longer
APART = 0.045  # of a day: the least difference that the dial shows clearly
ENDINGS = {"gnaw": "worm", "husk": "husk", "rootling": "rootling", "ember": "ember", "hunger": "hunger",
           "fall": "fall"}  # fmt: skip

type Bag = frozenset[Any]


def ending(film: dict[str, Any]) -> str:
    if film["result"]["status"] == "won":
        return "bloom"
    return next(ENDINGS[e["by"]] for e in film["frames"][-1]["events"] if e["kind"] == "death")


def cost(bags: list[Bag]) -> int:
    """How often things come and go when the bags are seen in this order, beginning with an empty one."""
    return sum(len(a ^ b) for a, b in itertools.pairwise([frozenset(), *bags]))


def orders(
    clocks: list[float], bags: list[Bag], last: int | None = None
) -> list[tuple[int, tuple[int, ...]]]:
    """Every order that the dial allows, with its cost, best first. `last`, if given, is the end."""
    count = len(clocks)
    seen: dict[tuple[int, ...], int] = {}
    # A new day begins wherever the dial jumps back, so an order needs no more than this check.
    for order in itertools.permutations(range(count)):
        if last is not None and order[-1] != last:
            continue
        turns = sum(clocks[b] < clocks[a] for a, b in itertools.pairwise(order))
        if clocks[order[0]] >= 0.2 and turns < DAYS:
            seen[order] = cost([bags[i] for i in order]) + DAY * turns
    return sorted((price, order) for order, price in seen.items())


def room(blocks: np.ndarray, pos: list[float]) -> float:
    """How much of the space around is free. Without room for a camera, a picture shows little."""
    x, y, z = (int(v) for v in pos)
    near = blocks[y : y + 5, max(0, z - 3) : z + 4, max(0, x - 3) : x + 4]
    return float((near == 0).mean())


def choose(film: dict[str, Any], seed: int) -> list[int]:
    """The frames, in their true order."""
    frames, size = film["frames"], film["size"]
    ids, counts = np.array(film["blocks"]).T
    blocks = np.repeat(ids, counts).astype(np.uint8).reshape(size[1], size[2], size[0])
    bags: list[Bag] = []
    rooms: dict[int, float] = {}
    bag: dict[str, int] = {}
    for n, frame in enumerate(frames):
        for x, y, z, block in frame.get("set", ()):
            blocks[y, z, x] = block
        bag = frame.get("inventory") or bag
        bags.append(frozenset(name for name, count in bag.items() if count))
        if n % 10 == 0 and 30 <= n < len(frames) - 91:
            rooms[n] = room(blocks, frame["player"]["pos"])
    end = len(frames) - 1
    rng = random.Random(seed)
    won = film["result"]["status"] == "won"
    # A run that is spent in narrow shafts has to do with less room.
    for tries in range(8000):
        early = sorted(rng.sample([n for n in rooms if rooms[n] > (0.38 if tries < 4000 else 0.2)], 4))
        # The last moments show what happened. Of a loss, the empty hearts tell which is the last of all.
        late = rng.randint(24, 30) if won else rng.randint(5, 9)
        moments = [*early, end - late - rng.randint(30, 50), end - late, end]
        clocks = [frames[n]["day"] for n in moments]
        gaps = [
            abs((a - b + 0.5) % 1 - 0.5) for a, b in itertools.combinations(clocks if won else clocks[:6], 2)
        ]
        spread = all(b - a >= 90 for a, b in itertools.pairwise(moments[:4]))
        if not spread or min(gaps) < 0.02 or sum(gap < APART for gap in gaps) > 1:
            continue
        by_dial = sorted(range(7), key=lambda i: (clocks[i] - 0.3) % 1)
        wrong = sum(a > b for a, b in itertools.combinations(by_dial, 2))
        if wrong < WRONG:
            continue
        ranked = orders(clocks, [bags[n] for n in moments], None if won else 6)
        truth = tuple(range(7))
        if ranked[0][1] == truth and ranked[1][0] >= ranked[0][0] + 2:
            return moments
    raise RuntimeError("no seven moments of this run have one order only")
