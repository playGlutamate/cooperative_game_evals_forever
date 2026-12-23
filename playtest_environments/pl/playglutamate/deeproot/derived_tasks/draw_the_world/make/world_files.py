"""Write the task's data: block looks, example worlds and pictures, and the hidden worlds and cameras.

uv run python world_files.py

The example pictures come from the reference solution. `tests/` checks it against a second painter, which was
written from the instruction alone.
"""

from __future__ import annotations

import gzip
import itertools
import json
import math
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
TASK = HERE.parent / "task"
ENVIRONMENT = HERE.parents[2] / "environment"
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(p) for p in (ENVIRONMENT, REPOSITORY, TASK / "solution" / "painter")]

COLOURS = {
    "bedstone": "2c2733", "stone": "8d8f98", "dirt": "8a5f4e", "grass": "78b04a", "sand": "ead7a0",
    "log": "6e4736", "leaves": "3f8447", "pale_log": "d9d3c6", "amber_leaves": "e39a35", "plank": "c08d57",
    "workbench": "a86f3f", "furnace": "6a6d78", "coal_ore": "50505c", "iron_ore": "bd9484",
    "deeprock": "473d63", "rootrock": "5d3f63", "moss": "2f8c74", "root": "8c4a52", "berry_bush": "b8405e",
    "bare_bush": "5a8a4c", "sapling": "b9ea7c", "blossom": "ff9fc4", "heartwood": "a8683e", "snow": "f2f6fb",
    "blight": "5d5560", "gall": "b7c23c",
}  # fmt: skip
GLOW = {
    "torch": ("ffcf70", 14),
    "heartroot": ("ffb35c", 12),
    "glowcap": ("8ff0e0", 9),
    "ember": ("ffb02e", 13),
}
CLEAR = ("air", "tall_grass", "flower_red", "flower_blue")
EXAMPLE_SEEDS = (71804, 71805)
# Unlike the examples: other worlds, and one that is cut to another size.
HIDDEN = ((90211, None), (90212, None), (90213, None), (90216, (5, 0, 41, 52)))
VIEWS = ("above", "ground", "water", "deep", "side")
SIZE = (320, 200)


def looks() -> dict[str, dict[str, Any]]:
    def rgb(code: str) -> list[int]:
        return [int(code[i : i + 2], 16) for i in (0, 2, 4)]

    table: dict[str, dict[str, Any]] = {name: {"kind": "clear"} for name in CLEAR}
    table["water"] = {"kind": "water"}
    table |= {name: {"kind": "solid", "colour": rgb(code)} for name, code in COLOURS.items()}
    table |= {n: {"kind": "solid", "colour": rgb(c), "glow": glow} for n, (c, glow) in GLOW.items()}
    return table


def world(seed: int, cut: tuple[int, int, int, int] | None = None) -> dict[str, Any]:
    """`cut` keeps a part: the first x and z, and how many of each."""
    from deeproot.blocks import PALETTE, SX, SY, SZ
    from deeproot.engine import Game

    blocks = np.frombuffer(bytes(Game(seed).blocks), np.uint8).reshape(SY, SZ, SX)
    if cut:
        x, z, wide, deep = cut
        blocks = blocks[:, z : z + deep, x : x + wide]
    tall, deep, wide = blocks.shape
    runs = [[int(block), len(list(run))] for block, run in itertools.groupby(blocks.reshape(-1).tolist())]
    return {"size": {"x": wide, "y": tall, "z": deep}, "palette": list(PALETTE), "blocks": runs}


def cameras(data: dict[str, Any], seed: int) -> list[dict[str, Any]]:
    """From above, from the ground, from the ground with water in sight, from deep below, and from outside."""
    from painter import Painter

    painter, rng = Painter(data), random.Random(seed)
    wide, tall, deep = painter.size
    solid, out = painter.solid[1:-1, 1:-1, 1:-1], []
    for view in VIEWS:
        for tries in itertools.count():
            if tries > 20_000:
                raise RuntimeError(f"no {view} view in world {seed}")
            day = rng.uniform(0.6, 2.5)
            sun = [math.cos(day), math.sin(day), rng.uniform(0.2, 0.6)]
            turn, middle = rng.uniform(0, 360), (wide / 2, deep / 2)
            if view in ("above", "side"):
                far, y = (46, tall + rng.uniform(2, 12)) if view == "above" else (50, rng.uniform(18, 34))
                x = middle[0] - math.sin(math.radians(turn)) * far
                z = middle[1] + math.cos(math.radians(turn)) * far
                pitch = rng.uniform(-38, -28) if view == "above" else rng.uniform(-14, 4)
            else:
                x, z = rng.uniform(4, wide - 4), rng.uniform(4, deep - 4)
                column = solid[:, int(z), int(x)]
                floors = [y for y in range(1, tall - 3) if column[y - 1] and not column[y : y + 3].any()]
                floors = [y for y in floors if (y < 16) == (view == "deep")]
                if not floors:
                    continue
                y, pitch = rng.choice(floors) + 1.6, rng.uniform(-18, 8)
            place = {"x": x, "y": y, "z": z, "yaw": turn, "pitch": pitch, "fov": rng.uniform(50, 85)}
            camera: dict[str, Any] = {k: round(v, 3) for k, v in place.items()}
            camera |= {"sun": [round(v, 3) for v in sun], "width": SIZE[0], "height": SIZE[1]}
            if worth_it(painter, camera) and (view != "water" or wet(painter, camera) > 0.08):
                out.append(camera)
                break
    return out


def worth_it(painter: Any, camera: dict[str, Any]) -> bool:
    """Enough different colours and enough edges, and nothing pressed against the lens."""
    small = painter.draw(camera | {"width": 64, "height": 40}).astype(int)
    kinds, counts = np.unique(small.reshape(-1, 3) // 12, axis=0, return_counts=True)
    edges = np.abs(np.diff(small, axis=1)).max(2) > 12
    return len(kinds) > 24 and counts.max() < 0.3 * counts.sum() and edges.mean() > 0.12


def wet(painter: Any, camera: dict[str, Any]) -> float:
    """The share of the picture that water changes."""
    small = camera | {"width": 64, "height": 40}
    before, water = painter.draw(small).astype(int), painter.water
    painter.water = np.zeros_like(water)
    dry = painter.draw(small).astype(int)
    painter.water = water
    return float((np.abs(before - dry).max(2) > 3).mean())


def save_world(path: Path, data: dict[str, Any]) -> None:
    path.write_bytes(gzip.compress(json.dumps(data, separators=(",", ":")).encode(), 9, mtime=0))


def main() -> None:
    table = json.dumps(looks(), indent=1).replace("[\n   ", "[").replace(",\n   ", ", ").replace("\n  ]", "]")
    for folder in (TASK / "workspace", TASK / "solution" / "painter", TASK / "verifier"):
        (folder / "blocks.json").write_text(table + "\n", encoding="utf-8")
    from painter import Painter

    for letter, seed in zip("ab", EXAMPLE_SEEDS, strict=True):
        data = world(seed)
        folder = TASK / "workspace" / "examples" / f"world_{letter}"
        folder.mkdir(parents=True, exist_ok=True)
        save_world(folder / "world.json.gz", data)
        chosen = cameras(data, seed)
        (folder / "cameras.json").write_text(json.dumps(chosen, indent=1) + "\n", encoding="utf-8")
        for n, camera in enumerate(chosen, 1):
            Image.fromarray(Painter(data).draw(camera)).save(folder / f"picture_{n}.png", optimize=True)
    for n, (seed, cut) in enumerate(HIDDEN, 1):
        data = world(seed, cut)
        save_world(TASK / "verifier" / "hidden" / f"world_{n}.json.gz", data)
        chosen = cameras(data, seed)
        file = TASK / "verifier" / "hidden" / f"cameras_{n}.json"
        file.write_text(json.dumps(chosen, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
