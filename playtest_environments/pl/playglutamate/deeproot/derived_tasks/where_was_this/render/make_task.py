"""Write the task's files: the world, the map, twelve photos and the truth. Needs Node with Playwright.

uv run python make_task.py            # everything
uv run python make_task.py --no-photos   # all but the photos, which differ a little between graphics drivers
"""

from __future__ import annotations

import argparse
import gzip
import json
import subprocess
import sys
import tempfile
from itertools import groupby
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from places import ENVIRONMENT, EYE, FOV, HEIGHT, SEED, WIDTH, choose

TASK = Path(__file__).resolve().parent.parent / "task"
SCALE = 14  # pixels for each block on the map
COLOURS = {
    "grass": (116, 166, 78), "dirt": (136, 98, 88), "sand": (231, 208, 152), "stone": (134, 136, 140),
    "snow": (240, 245, 252), "water": (58, 132, 170), "log": (92, 58, 48), "pale_log": (222, 216, 206),
    "leaves": (52, 112, 60), "amber_leaves": (214, 140, 48), "blight": (98, 88, 92),
    "sapling": (180, 255, 120),
    "berry_bush": (196, 60, 84), "bare_bush": (84, 132, 76), "tall_grass": (140, 186, 92),
    "flower_red": (214, 74, 84), "flower_blue": (110, 112, 214),
}  # fmt: skip


def world_file(blocks: np.ndarray, palette: list[str]) -> bytes:
    """No seed and no word on where it came from: only blocks."""
    runs = [[int(block), len(list(run))] for block, run in groupby(blocks.reshape(-1).tolist())]
    tall, deep, wide = blocks.shape
    data = {"size": {"x": wide, "y": tall, "z": deep}, "palette": palette, "blocks": runs}
    return gzip.compress(json.dumps(data, separators=(",", ":")).encode(), 9, mtime=0)


def draw_map(blocks: np.ndarray, palette: list[str]) -> Image.Image:
    """The highest block of every column from above, brighter where the land is higher, with a grid."""
    tall, deep, wide = blocks.shape
    margin = 28
    picture = Image.new("RGB", (wide * SCALE + margin, deep * SCALE + margin), (24, 20, 34))
    pen = ImageDraw.Draw(picture)
    for z in range(deep):
        for x in range(wide):
            y = max(h for h in range(tall) if blocks[h, z, x])
            colour = COLOURS.get(palette[blocks[y, z, x]], (150, 150, 150))
            light = 0.62 + (y - 20) * 0.025
            left, top = margin + x * SCALE, margin + z * SCALE
            shade = tuple(max(0, min(255, round(c * light))) for c in colour)
            pen.rectangle((left, top, left + SCALE - 1, top + SCALE - 1), fill=shade)
    for n in range(0, wide, 8):
        at = margin + n * SCALE
        pen.line((at, margin, at, picture.height), fill=(20, 16, 30))
        pen.line((margin, at, picture.width, at), fill=(20, 16, 30))
        pen.text((at + 3, 8), str(n), fill=(255, 255, 255))
        pen.text((6, at + 2), str(n), fill=(255, 255, 255))
    return picture


def take_photos(places: list[dict], seed: int) -> None:
    sys.path.insert(0, str(ENVIRONMENT / "web"))
    from deeproot.engine import Game
    from deeproot.film import Recorder
    from film_page import build_page

    shots = [
        {"eye": [p["x"] + 0.5, p["y"] + EYE, p["z"] + 0.5], "yaw": p["facing"], "day": p["hour"] / 24}
        for p in places
    ]
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        film = json.dumps(Recorder(Game(seed)).film()).encode()
        (folder / "page.html").write_text(build_page(film, "Nobody"), encoding="utf-8")
        plan = {"width": WIDTH, "height": HEIGHT, "fov": FOV, "shots": shots}
        (folder / "places.json").write_text(json.dumps(plan), encoding="utf-8")
        script = Path(__file__).with_name("photograph.js")
        subprocess.run(["node", script, folder / "page.html", folder / "places.json", folder], check=True)
        for file in sorted(folder.glob("photo_*.png")):
            with Image.open(file) as image:
                small = image.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            small.save(TASK / "workspace" / "photos" / f"{file.stem}.jpg", quality=88)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--no-photos", action="store_true")
    args = parser.parse_args()
    blocks, palette, places = choose()
    (TASK / "workspace" / "world.json.gz").write_bytes(world_file(blocks, palette))
    draw_map(blocks, palette).save(TASK / "workspace" / "map.png", optimize=True)
    truth = {
        f"photo_{n:02}": {k: p[k] for k in ("x", "z", "facing", "hour")} for n, p in enumerate(places, 1)
    }
    (TASK / "verifier" / "truth.json").write_text(json.dumps(truth, indent=2) + "\n", encoding="utf-8")
    if not args.no_photos:
        take_photos(places, SEED)
    for n, p in enumerate(places, 1):
        print(f"photo_{n:02}  {p['hour']:>5}h  x {p['x']} z {p['z']} y {p['y']} facing {p['facing']}")


if __name__ == "__main__":
    main()
