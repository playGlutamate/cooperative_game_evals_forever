"""What painters score that skip a part of the rule, or do not draw the world at all.

uv run python shortcuts.py    # the table in the README, in about a minute
"""

from __future__ import annotations

import gzip
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

TASK = Path(__file__).resolve().parent.parent / "task"
sys.path[:0] = [str(TASK / "solution" / "painter")]

import painter as reference  # noqa: E402

Painter = reference.Painter
type Array = np.ndarray[Any, Any]


def hidden() -> list[tuple[dict[str, Any], list[dict[str, Any]]]]:
    folder = TASK / "verifier" / "hidden"
    return [
        (json.loads(gzip.decompress(file.read_bytes())), json.loads(cameras.read_text(encoding="utf-8")))
        for file, cameras in zip(
            sorted(folder.glob("world_*")), sorted(folder.glob("cameras_*")), strict=True
        )
    ]


def right(picture: Array, truth: Array) -> float:
    return float((np.abs(picture.astype(int) - truth).max(2) <= 3).mean())


class SkyOnly(Painter):
    def _walk(self, start: Array, ways: Array, cells: Array) -> tuple[Array, Array, Array, Array]:
        count = len(ways)
        return np.full(count, -1), np.zeros(count, int), np.full(count, np.inf), np.zeros(count)


class SkyAndGround(Painter):
    """The sky, and below it one flat meadow at the usual height, in the sun."""

    def draw(self, camera: dict[str, Any]) -> Array:
        flat = {"size": {"x": 64, "y": 29, "z": 64}, "palette": ["air", "grass"],
                "blocks": [[0, 28 * 4096], [1, 4096]]}  # fmt: skip
        return Painter(flat).draw(camera)


class NoShadows(Painter):
    def _lit(self, *args: Array) -> Array:
        self.solid, whole = np.zeros_like(self.solid), self.solid
        colour = super()._lit(*args)
        self.solid = whole
        return colour


class NoLamps(Painter):
    def _spread(self, level: Array) -> Array:
        return np.zeros_like(level)


class NoWater(Painter):
    def __init__(self, world: dict[str, Any]) -> None:
        super().__init__(world)
        self.water = np.zeros_like(self.water)


class NoOpen(Painter):
    def __init__(self, world: dict[str, Any]) -> None:
        super().__init__(world)
        self.open = np.ones_like(self.open)


def without_haze(world: dict[str, Any], camera: dict[str, Any]) -> Array:
    """Undone by moving the haze's colour onto each block's own is not possible, so the rule is patched."""
    clip = np.clip

    def patched(a: Array, low: float, high: float) -> Array:
        return np.zeros_like(a) if high == 0.8 else clip(a, low, high)

    np.clip = patched  # type: ignore[assignment]
    try:
        return Painter(world).draw(camera)
    finally:
        np.clip = clip  # type: ignore[assignment]


def examples() -> list[Array]:
    files = sorted((TASK / "workspace" / "examples").glob("*/picture_*.png"))
    return [np.asarray(Image.open(file)) for file in files]


def scores() -> dict[str, list[float]]:
    """The share of right pixels in each of the 20 pictures."""
    shown = examples()
    ways: dict[str, Callable[[dict[str, Any], dict[str, Any], Array], float]] = {
        "One plain colour, as in the empty painter": lambda w, c, t: right(
            np.broadcast_to(np.array([198, 222, 236]), t.shape), t
        ),
        "The best plain colour for each picture": lambda w, c, t: max(
            right(np.broadcast_to(colour, t.shape), t)
            for colour in np.unique(t[::9, ::9].reshape(-1, 3), axis=0)
        ),
        "The example picture that fits best": lambda w, c, t: max(right(e, t) for e in shown),
        "The sky only": lambda w, c, t: right(SkyOnly(w).draw(c), t),
        "The sky and a flat meadow": lambda w, c, t: right(SkyAndGround(w).draw(c), t),
        "Everything but the shadows": lambda w, c, t: right(NoShadows(w).draw(c), t),
        "Everything but the lamp light": lambda w, c, t: right(NoLamps(w).draw(c), t),
        "Everything but the open sky's light": lambda w, c, t: right(NoOpen(w).draw(c), t),
        "Everything but the haze": lambda w, c, t: right(without_haze(w, c), t),
        "Everything but the water": lambda w, c, t: right(NoWater(w).draw(c), t),
    }
    pictures = [(w, c, Painter(w).draw(c)) for w, cameras in hidden() for c in cameras]
    return {name: [way(w, c, t) for w, c, t in pictures] for name, way in ways.items()}


if __name__ == "__main__":
    print("| Painter | Reward | Pictures at 98% |\n|---|---|---|")
    for name, shares in scores().items():
        print(f"| {name} | {np.mean(shares):.2f} | {sum(s >= 0.98 for s in shares)} of {len(shares)} |")
