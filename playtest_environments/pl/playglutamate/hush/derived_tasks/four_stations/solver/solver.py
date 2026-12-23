"""Exhaustive search over the real engine: the fewest rounds that win, and what cannot win at all.

It sees everything, so it says what is possible, not what a crew with four different screens will manage.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, replace
from functools import cache
from heapq import heappop, heappush
from itertools import pairwise, permutations, product
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3] / "environment"))

from hush.engine import (  # noqa: E402
    DIRECTIONS,
    GEARS,
    HULL,
    Cell,
    Dive,
    Gear,
    Level,
    Outcome,
    begin,
    distances,
    fire_decoy,
    load_level,
    steer,
)

LEVEL = HERE.parents[3] / "environment" / "levels" / "the_cave.txt"


@dataclass(frozen=True, slots=True)
class Orders:
    """One round: which way the decoy goes (or none), the gear and the course."""

    decoy: str | None
    gear: Gear
    path: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Limits:
    gears: tuple[Gear, ...] = tuple(Gear)
    decoys: bool = True
    hull: int = HULL


@cache
def _courses(level: Level, sub: Cell, divers: tuple[Cell, ...], steps: int) -> tuple[tuple[str, ...], ...]:
    """One course for each place it can end and set of divers it can pick up. Never into rock."""
    seen, courses = set(), []
    for length in range(steps + 1):
        for path in product(DIRECTIONS, repeat=length):
            at, met = sub, set()
            for name in path:
                at = (at[0] + DIRECTIONS[name][0], at[1] + DIRECTIONS[name][1])
                if level.is_rock(at):
                    break
                if at in divers:
                    met.add(at)
            else:
                key = (at, frozenset(met))
                if key not in seen:
                    seen.add(key)
                    courses.append(path)
    return tuple(courses)


type _Line = tuple[Orders, _Line] | None


def _place(dive: Dive) -> tuple[object, ...]:
    return (
        dive.sub, dive.beast, dive.mood, dive.target, dive.stunned, dive.divers, dive.decoy, dive.decoy_left,
    )  # fmt: skip


class _Seen:
    """Drops a position when an earlier one was the same with at least as much of every supply."""

    def __init__(self) -> None:
        self._best: dict[tuple[object, ...], list[tuple[int, int, int, int]]] = {}

    def add(self, dive: Dive) -> bool:
        new = (dive.air, dive.battery, dive.decoys, dive.hull)
        known = self._best.setdefault(_place(dive), [])
        if any(all(a >= b for a, b in zip(old, new, strict=True)) for old in known):
            return False
        known[:] = [old for old in known if not all(b >= a for a, b in zip(old, new, strict=True))]
        known.append(new)
        return True


def _most_steps(rounds: int, battery: int, gears: tuple[Gear, ...]) -> int:
    """No crew can move further than this: every gear, with battery spent at the best price per step."""
    base = min(GEARS[g].steps for g in gears)
    best = max(((GEARS[g].steps - base) / GEARS[g].battery for g in gears if GEARS[g].battery), default=0)
    fastest = max(GEARS[g].steps for g in gears)
    return min(rounds * fastest, int(rounds * base + battery * best))


@cache
def _way_left(level: Level, sub: Cell, divers: tuple[Cell, ...]) -> int:
    """Steps on the shortest tour past every diver still out there and on to the exit."""
    orders = ((sub, *order, level.exit) for order in permutations(divers))
    return min(sum(distances(level, b)[a] for a, b in pairwise(order)) for order in orders)


def shortest_win(level: Level, limits: Limits | None = None, haste: int = 1) -> list[Orders] | None:
    """Best first by rounds used plus a lower bound on the rounds left, so the first win is a shortest one.

    A `haste` above 1 weighs the rounds left more. That finds a win much sooner, but maybe not a shortest one.
    None always means that no win exists.
    """
    limits = limits or Limits()

    def bound(dive: Dive) -> int | None:
        way = _way_left(level, dive.sub, dive.divers)
        for rounds in range(dive.air + 1):
            if _most_steps(rounds, dive.battery, limits.gears) >= way:
                return rounds
        return None

    start = replace(begin(level), hull=limits.hull)
    seen, count, tried = _Seen(), 0, 0
    first = bound(start)
    queue: list[tuple[int, int, int, Dive, _Line]] = [] if first is None else [(first, 0, 0, start, None)]
    while queue:
        _, _, _, dive, line = heappop(queue)
        tried += 1
        if dive.outcome is Outcome.WON:
            print(f"{tried} positions tried", file=sys.stderr)
            return _unroll(line)
        shots = [None, *DIRECTIONS] if limits.decoys and dive.decoys else [None]
        for shot in shots:
            armed = fire_decoy(level, dive, shot) if shot else dive
            if shot and armed.decoy == dive.sub:
                continue
            for gear in limits.gears:
                if GEARS[gear].battery > dive.battery:
                    continue
                ready = replace(armed, gear=gear)
                for path in _courses(level, dive.sub, dive.divers, GEARS[gear].steps):
                    after = steer(level, ready, path)
                    if after.outcome not in (Outcome.PLAYING, Outcome.WON):
                        continue
                    left = 0 if after.outcome is Outcome.WON else bound(after)
                    if left is None or not seen.add(after):
                        continue
                    count += 1
                    used = start.air - after.air
                    item = (used + haste * left, -used, count, after, (Orders(shot, gear, path), line))
                    heappush(queue, item)
    print(f"{tried} positions tried", file=sys.stderr)
    return None


def _unroll(line: _Line) -> list[Orders]:
    orders: list[Orders] = []
    while line:
        order, line = line
        orders.append(order)
    return orders[::-1]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-decoys", action="store_true")
    parser.add_argument("--hull", type=int, default=HULL)
    parser.add_argument("--gears", nargs="+", type=Gear, default=list(Gear))
    parser.add_argument("--haste", type=int, default=1, help="above 1: any win, sooner")
    args = parser.parse_args()
    win = shortest_win(
        load_level(LEVEL), Limits(tuple(args.gears), not args.no_decoys, args.hull), args.haste
    )
    print(f"win: {len(win)} rounds" if win else "no win")
    for number, step in enumerate(win or [], 1):
        print(number, step.decoy or "-", step.gear.value, " ".join(step.path) or "stay")
