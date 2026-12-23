"""Shrink the game's own sprites to 20 by 20 pixels and 15-bit colour: `uv run python <this file>`.

Writes `tiles.png` and `tiles.bin` into `task/workspace/`.
"""

from __future__ import annotations

import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
ENVIRONMENT = TASK.parents[1] / "environment"
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(ENVIRONMENT), str(REPOSITORY)]

from carrot_count_sheep.render import TILE, draw  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

SIDE, COLUMNS = 20, 9
BIGGEST_SHEEP = 20
WHITE = (255, 255, 255)
ZERO = (42, 22, 70, 64)


def cell(ground: str = ".", sheep: int = 0, *, carrot: bool = False) -> Image.Image:
    """One cell, drawn with grass on both sides: at the edge of a board the game moves two-digit numbers."""
    state = {
        "grid": [f".{ground}."],
        "sheep": [[1, 0, sheep]] if sheep else [],
        "players": [[1, 0]] if carrot else [],
    }
    picture = draw(state).convert("RGB")
    if sheep and sheep % 10 == 0:  # the game has no picture of a 0
        ImageDraw.Draw(picture).ellipse(
            tuple(TILE + v if i % 2 == 0 else v for i, v in enumerate(ZERO)), WHITE, 0, 8
        )
    return picture.crop((TILE, 0, 2 * TILE, TILE)).resize((SIDE, SIDE), Image.Resampling.LANCZOS)


def sign(colour: tuple[int, int, int], strokes: list[list[tuple[int, int]]]) -> Image.Image:
    """A white mark on a coloured square, drawn large and shrunk."""
    big = Image.new("RGB", (SIDE * 8, SIDE * 8), colour)
    for stroke in strokes:
        ImageDraw.Draw(big).line([(x * 8, y * 8) for x, y in stroke], WHITE, 26, "curve")
    return big.resize((SIDE, SIDE), Image.Resampling.LANCZOS)


def tiles() -> list[Image.Image]:
    """In the order that the instruction lists them."""
    return [
        cell("."),
        cell("#"),
        cell("~"),
        cell("P"),
        cell(carrot=True),
        *(cell(sheep=n) for n in range(1, BIGGEST_SHEEP + 1)),
        sign((24, 140, 60), [[(5, 10), (9, 14), (15, 6)]]),
        sign((200, 40, 40), [[(6, 6), (14, 14)], [(14, 6), (6, 14)]]),
    ]


def to_gba(image: Image.Image) -> bytes:
    """Two bytes a pixel, little-endian: red in the lowest five bits, then green, then blue."""
    data = image.tobytes()
    return b"".join(
        (r >> 3 | g >> 3 << 5 | b >> 3 << 10).to_bytes(2, "little")
        for r, g, b in zip(data[::3], data[1::3], data[2::3], strict=True)
    )


def main() -> None:
    drawn = [tile.point(lambda v: v & 0xF8) for tile in tiles()]
    sheet = Image.new("RGB", (COLUMNS * SIDE, -(-len(drawn) // COLUMNS) * SIDE))
    for i, tile in enumerate(drawn):
        sheet.paste(tile, (i % COLUMNS * SIDE, i // COLUMNS * SIDE))
    target = TASK / "task" / "workspace"
    sheet.save(target / "tiles.png")
    (target / "tiles.bin").write_bytes(b"".join(to_gba(tile) for tile in drawn))


if __name__ == "__main__":
    main()
