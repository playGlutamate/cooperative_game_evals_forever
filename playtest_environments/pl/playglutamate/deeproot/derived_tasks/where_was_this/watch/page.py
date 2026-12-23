"""An attempt at this task: each photo beside the view from the answered place, and a map with both."""

import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent / "task"
sys.path.insert(0, str(HERE.parents[2] / "environment" / "web"))

from answer_page import answer_of, build, picture, read  # noqa: E402

TREES = ("log", "leaves", "bush")
PASSABLE = {"air", "tall_grass", "flower_red", "flower_blue", "torch", "water", "sapling"}
# What the player needs to draw a world without a film.
PLAYER = ("math", "film", "art", "world", "shaders", "actors", "particles", "renderer", "director", "player")


def grounds(world: dict) -> list[int]:
    """For each column, `z * 64 + x`, the height on which a camera stands. Trees and bushes do not count."""
    wide, deep = world["size"]["x"], world["size"]["z"]
    ground, at = [0] * (wide * deep), 0
    for number, count in world["blocks"]:
        name = world["palette"][number]
        if name not in PASSABLE and not any(tree in name for tree in TREES):
            for n in range(at, at + count):
                ground[n % (wide * deep)] = n // (wide * deep) + 1
        at += count
    return ground


def page_of(folder: Path, note: str) -> str:
    workspace = TASK / "workspace"
    truth = json.loads((TASK / "verifier" / "truth.json").read_text(encoding="utf-8"))
    world, answer = json.loads(gzip.decompress((workspace / "world.json.gz").read_bytes())), answer_of(folder)
    photos = [
        {"name": name, "true": true, "given": answer.get(name),
         "photo": picture(workspace / "photos" / f"{name}.jpg")}
        for name, true in truth.items()
    ]  # fmt: skip
    start = {
        "pos": [32.5, 40, 32.5],
        "yaw": 0,
        "pitch": 0,
        "health": 20,
        "food": 20,
        "held": "",
        "act": "idle",
    }
    film = {
        "schema": "deeproot-film/1",
        "size": [world["size"][key] for key in "xyz"],
        "palette": world["palette"],
        "blocks": world["blocks"],
        "frames": [{"step": 0, "day": 0.3, "player": start, "mobs": []}],
    }
    return build(
        read(folder), note, HERE / "page.js", tuple(f"{name}.js" for name in PLAYER),
        photos=photos, film=film, ground=grounds(world), map=picture(workspace / "map.png"),
    )  # fmt: skip
