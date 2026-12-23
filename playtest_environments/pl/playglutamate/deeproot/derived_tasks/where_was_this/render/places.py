"""Choose where the photos are taken, and cast rays through the world.

The caster knows blocks only: no light, no clouds and no blades of grass. It picks places that show enough
to be found again, and `solver/` uses it to look for them.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
ENVIRONMENT = HERE.parents[2] / "environment"
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(p) for p in (ENVIRONMENT, REPOSITORY) if str(p) not in sys.path]

EYE = 1.6  # above the ground the camera stands on
FOV = 55.0  # degrees from the top to the bottom of a picture
WIDTH, HEIGHT = 640, 400
SEED = 71803
# Hours of the day. The film's `day` is hours / 24.
HOURS = (7.0, 8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5, 15.5, 16.75, 21.5, 2.5)


def rays(yaw: float, columns: int, rows: int) -> np.ndarray:
    """Directions through the middle of each cell of a picture, `rows` by `columns` by 3."""
    high = math.tan(math.radians(FOV / 2))
    x = ((np.arange(columns) + 0.5) / columns * 2 - 1) * high * WIDTH / HEIGHT
    y = (1 - (np.arange(rows) + 0.5) / rows * 2) * high
    right, up = np.meshgrid(x, y)
    a = math.radians(yaw)
    ahead = np.array([math.sin(a), 0, -math.cos(a)])
    side = np.array([math.cos(a), 0, math.sin(a)])
    out = ahead + right[..., None] * side + up[..., None] * np.array([0, 1, 0])
    return out / np.linalg.norm(out, axis=-1, keepdims=True)


def cast(blocks: np.ndarray, seen: np.ndarray, eyes: np.ndarray, ways: np.ndarray, far: float = 100.0) -> Any:
    """First visible block along each ray: its id (0 for none), the face that was hit (0 to 2), and how far.

    `blocks` is indexed [y, z, x], `seen` says for each id whether it can be seen, and `eyes` and `ways` are
    n by 3 in the order x, y, z.
    """
    size = np.array(blocks.shape)[[2, 0, 1]]
    ways = np.where(np.abs(ways) < 1e-9, 1e-9, ways)
    cell, step = np.floor(eyes).astype(np.int32), np.sign(ways).astype(np.int32)
    delta = 1 / np.abs(ways)
    edge = np.where(step > 0, cell + 1 - eyes, eyes - cell) * delta
    count = len(eyes)
    found, face, depth = np.zeros(count, np.uint8), np.zeros(count, np.uint8), np.full(count, far)
    live = np.arange(count)
    while len(live):
        axis = edge.argmin(1)
        line = np.arange(len(live))
        gone = edge[line, axis]
        cell[line, axis] += step[line, axis]
        edge[line, axis] += delta[line, axis]
        inside = ((cell >= 0) & (cell < size)).all(1)
        # A ray that is above the world and climbing, or beyond a side and leaving, meets nothing more.
        leaving = (((cell < 0) & (step < 0)) | ((cell >= size) & (step > 0))).any(1) | (gone > far)
        block = np.zeros(len(live), np.uint8)
        block[inside] = blocks[cell[inside, 1], cell[inside, 2], cell[inside, 0]]
        hit = seen[block] & inside
        found[live[hit]], face[live[hit]], depth[live[hit]] = block[hit], axis[hit], gone[hit]
        keep = ~(hit | leaving)
        live, cell, step, delta, edge = live[keep], cell[keep], step[keep], delta[keep], edge[keep]
    return found, face, depth


def standing(blocks: np.ndarray, solid: np.ndarray, leafy: np.ndarray) -> dict[tuple[int, int], int]:
    """For each column where a camera can stand, the height of its ground. Trees and bushes do not count."""
    out = {}
    tall, deep, wide = blocks.shape
    for z in range(deep):
        for x in range(wide):
            column = blocks[:, z, x]
            firm = [y for y in range(tall - 3) if solid[column[y]] and not leafy[column[y]]]
            if firm and not solid[column[firm[-1] + 1]] and not solid[column[firm[-1] + 2]]:
                out[x, z] = firm[-1] + 1
    return out


def choose(seed: int = SEED) -> tuple[np.ndarray, list[str], list[dict[str, Any]]]:
    """The world and twelve places in it, spread out, each with a view that has something to recognise."""
    from deeproot.blocks import BLOCKS, PALETTE, SX, SY, SZ
    from deeproot.engine import Game

    blocks = np.frombuffer(bytes(Game(seed).blocks), np.uint8).reshape(SY, SZ, SX)
    solid = np.array([b.solid for b in BLOCKS])
    leafy = np.array(["log" in n or "leaves" in n or "bush" in n for n in PALETTE])
    seen = np.array([n not in {"air", "tall_grass", "flower_red", "flower_blue", "torch"} for n in PALETTE])
    ground = standing(blocks, solid, leafy)
    wet = {i for i, n in enumerate(PALETTE) if n in {"water", "sapling"}}
    rng = random.Random(seed)
    spots = [s for s in ground if 3 <= s[0] < SX - 3 and 3 <= s[1] < SZ - 3]
    rng.shuffle(spots)
    places: list[dict[str, Any]] = []
    for x, z in spots:
        y = ground[x, z]
        if blocks[y, z, x] in wet or any(math.hypot(x - p["x"], z - p["z"]) < 9 for p in places):
            continue
        yaw = rng.randrange(360)
        ways = rays(yaw, 48, 30).reshape(-1, 3)
        eyes = np.tile([x + 0.5, y + EYE, z + 0.5], (len(ways), 1))
        found, _, depth = cast(blocks, seen, eyes, ways)
        kinds = np.bincount(found, minlength=len(PALETTE)) / len(found)
        land = depth[found > 0]
        # Enough land, enough of it far away, enough different things, and nothing pressed against the lens.
        if len(land) < 0.4 * len(found) or np.median(land) < 7 or np.quantile(land, 0.02) < 1.5:
            continue
        if (land > 15).mean() < 0.2 or (kinds[1:] > 0.01).sum() < 5:
            continue
        places.append({"x": x, "z": z, "y": y, "facing": yaw, "hour": HOURS[len(places)]})
        if len(places) == len(HOURS):
            rng.shuffle(places)
            return blocks, list(PALETTE), places
    raise ValueError(f"seed {seed} has only {len(places)} good places")
