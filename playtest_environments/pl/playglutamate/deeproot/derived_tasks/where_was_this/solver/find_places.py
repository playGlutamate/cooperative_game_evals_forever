"""Find the photos' places from the agent's own files alone: evidence that the task can be solved.

For every place where a camera can stand and every direction, it works out which block each part of the
picture would show. The right guess is the one whose parts, grouped by block and face, each have about one
colour. So the program needs no idea of what grass or snow looks like, and light and haze do not matter much.

    uv run python find_places.py     # about 20 seconds on four cores
"""

from __future__ import annotations

import gzip
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "render"))

from places import EYE, cast, rays, standing  # noqa: E402

WORKSPACE = HERE.parent / "task" / "workspace"
TURNS, LEVELS, LOW, HIGH = 120, 30, -30.0, 30.0  # the panorama around each place, in cells and degrees
COARSE, FINE = (24, 15), (64, 40)
CLEAR = {"air", "tall_grass", "flower_red", "flower_blue", "torch"}


def load_world() -> tuple[np.ndarray, list[str]]:
    data = json.loads(gzip.decompress((WORKSPACE / "world.json.gz").read_bytes()))
    ids, counts = np.array(data["blocks"]).T
    size = data["size"]
    return np.repeat(ids, counts).astype(np.uint8).reshape(size["y"], size["z"], size["x"]), data["palette"]


def explained(kinds: np.ndarray, colours: np.ndarray) -> np.ndarray:
    """For each guess, a row of `kinds`: how much of the picture's colour differences its blocks explain."""
    guesses, pixels = kinds.shape
    groups = int(kinds.max()) + 1
    where = (kinds + np.arange(guesses)[:, None] * groups).reshape(-1)
    count = np.bincount(where, minlength=guesses * groups)
    between = np.zeros(guesses * groups)
    for c in range(3):
        total = np.bincount(where, np.tile(colours[:, c], guesses), guesses * groups)
        between += total**2 / np.maximum(count, 1)
    # Many small groups explain anything, so each one costs a little.
    used = (count.reshape(guesses, groups) > 0).sum(1)
    whole = pixels * (colours.mean(0) ** 2).sum()
    spread = (colours**2).sum() - whole
    return (between.reshape(guesses, groups).sum(1) - whole) / spread - 0.004 * used


def photo_colours(file: Path, size: tuple[int, int]) -> np.ndarray:
    with Image.open(file) as image:
        small = np.asarray(image.convert("RGB").resize(size, Image.Resampling.BOX), float).reshape(-1, 3)
    light = small.sum(1, keepdims=True) + 30
    return np.hstack([small / light * 2, light / light.mean() * 0.35])[:, [0, 1, 3]]


def setup() -> None:
    global BLOCKS, SEEN, PHOTOS, LOOKUP, AROUND
    BLOCKS, palette = load_world()
    SEEN = np.array([name not in CLEAR for name in palette])
    PHOTOS = [photo_colours(f, COARSE) for f in sorted((WORKSPACE / "photos").glob("*.jpg"))]
    ways = rays(0, *COARSE).reshape(-1, 3)
    turn = np.degrees(np.arctan2(ways[:, 0], -ways[:, 2])) / 360 * TURNS
    level = (np.degrees(np.arcsin(ways[:, 1])) - LOW) / (HIGH - LOW) * LEVELS
    column = np.round(turn[None] + np.arange(TURNS)[:, None]).astype(int) % TURNS
    LOOKUP = column * LEVELS + np.clip(level.astype(int), 0, LEVELS - 1)
    a, b = np.meshgrid(np.radians(np.arange(TURNS) * 360 / TURNS), np.arange(LEVELS), indexing="ij")
    b = np.radians(LOW + (b + 0.5) * (HIGH - LOW) / LEVELS)
    AROUND = np.stack([np.sin(a) * np.cos(b), np.sin(b), -np.cos(a) * np.cos(b)], -1).reshape(-1, 3)


def scan(places: list[tuple[int, int, int]]) -> list[list[tuple[float, int, int, int, int]]]:
    """For each photo, the best direction at each of these places."""
    eyes = np.repeat(np.array([[x + 0.5, y + EYE, z + 0.5] for x, y, z in places]), len(AROUND), 0)
    found, face, _ = cast(BLOCKS, SEEN, eyes, np.tile(AROUND, (len(places), 1)))
    views = (found.astype(np.int64) * 3 + face).reshape(len(places), -1)
    out: list[list[tuple[float, int, int, int, int]]] = [[] for _ in PHOTOS]
    for (x, y, z), view in zip(places, views, strict=True):
        kinds = view[LOOKUP]
        for n, colours in enumerate(PHOTOS):
            score = explained(kinds, colours)
            best = int(score.argmax())
            out[n].append((float(score[best]), x, y, z, best * 360 // TURNS))
    return out


def refine(job: tuple[int, list[tuple[float, int, int, int, int]]]) -> tuple[float, int, int, int]:
    """Looks again at the best guesses, with a sharper picture and in steps of one degree."""
    n, guesses = job
    colours = photo_colours(sorted((WORKSPACE / "photos").glob("*.jpg"))[n], FINE)
    results = []
    for _, x, y, z, yaw in guesses:
        turns = range(yaw - 4, yaw + 5)
        ways = np.concatenate([rays(t, *FINE).reshape(-1, 3) for t in turns])
        found, face, _ = cast(BLOCKS, SEEN, np.tile([x + 0.5, y + EYE, z + 0.5], (len(ways), 1)), ways)
        score = explained((found.astype(np.int64) * 3 + face).reshape(len(turns), -1), colours)
        results.append((float(score.max()), x, z, turns[int(score.argmax())] % 360))
    return max(results)


def solve() -> dict[str, dict[str, int]]:
    blocks, palette = load_world()
    leafy = np.array(["log" in n or "leaves" in n or "bush" in n for n in palette])
    solid = np.array([n not in CLEAR | {"water", "glowcap", "ember"} for n in palette])
    places = [(x, y, z) for (x, z), y in standing(blocks, solid, leafy).items()]
    names = [f.stem for f in sorted((WORKSPACE / "photos").glob("*.jpg"))]
    with Pool(initializer=setup) as pool:
        parts = pool.map(scan, [places[i : i + 40] for i in range(0, len(places), 40)], chunksize=1)
        best = [sorted((g for part in parts for g in part[n]), reverse=True)[:12] for n in range(len(names))]
        found = pool.map(refine, list(enumerate(best)), chunksize=1)
    return {name: {"x": x, "z": z, "facing": yaw} for name, (_, x, z, yaw) in zip(names, found, strict=True)}


if __name__ == "__main__":
    print(json.dumps(solve(), indent=2))
