"""One carrot's life, for the grader and for `look.py`: it grows, stays, is bitten and heals."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from evercarrot.field import NUMBERS, SIZE, Net, Numbers, bite, colours, grow, one_cell
from evercarrot.picture import carrot, error

GROWN, STAYED, HEALED = 64, 400, 500  # steps after which it is looked at. It is bitten right after the second
MARK = 0.002  # a carrot with a larger error is not right. One without a face has 0.003
NEEDED = {"grown": 0.8, "stayed": 0.8, "healed": 0.4}  # the share of carrots that must be right at each look
LARGEST_FILE = 1_000_000
LARGEST_NUMBER = 1e6


@dataclass(frozen=True, slots=True)
class Bite:
    """All cells around a place, or if `cut` is given, all on one side of a line through it."""

    x: int
    y: int
    radius: int = 0
    cut: tuple[int, int] | None = None

    def of(self, field: Numbers) -> Numbers:
        if self.cut is None:
            return bite(field, self.x, self.y, self.radius)
        rows, columns = np.mgrid[:SIZE, :SIZE]
        left = field.copy()
        left[(columns - self.x) * self.cut[0] + (rows - self.y) * self.cut[1] > 0] = 0
        return left


def live(rule: Net, seed: int, bitten: Bite) -> tuple[float, float, float]:
    """The errors after growing, after staying, and after healing."""
    field, found = one_cell(), []
    for step in range(HEALED):
        if step == GROWN:
            found.append(error(colours(field)))
        if step == STAYED:
            found.append(error(colours(field)))
            field = bitten.of(field)
        field = grow(field, rule, seed, step)
    return found[0], found[1], error(colours(field))


def count(lives: list[tuple[float, float, float]]) -> dict[str, tuple[int, int]]:
    """For each look, how many carrots are right and how many must be."""
    return {
        look: (sum(life[n] <= MARK for life in lives), math.ceil(share * len(lives)))
        for n, (look, share) in enumerate(NEEDED.items())
    }


def read(path: Path) -> list[float]:
    """The numbers of a net. Raises ValueError with a sentence for anything else."""
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"{path.name} is missing")
    if path.stat().st_size > LARGEST_FILE:
        raise ValueError(f"{path.name} is larger than a million bytes")
    try:
        data = json.loads(path.read_bytes())
    except (ValueError, RecursionError):
        raise ValueError(f"{path.name} is not JSON") from None
    if not isinstance(data, list) or len(data) != NUMBERS:
        raise ValueError(f"{path.name} is not one list of {NUMBERS} numbers")
    for value in data:
        # `type`, because True is an int too. A huge int cannot become a float, so it is compared first.
        if type(value) not in (int, float) or not abs(value) <= LARGEST_NUMBER:
            raise ValueError(f"{path.name} holds something that is no number up to {LARGEST_NUMBER:,.0f}")
    return [float(value) for value in data]


def nothing_grown() -> float:
    return error(np.zeros_like(carrot()))
