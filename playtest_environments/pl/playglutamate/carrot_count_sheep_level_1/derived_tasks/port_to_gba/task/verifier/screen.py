"""What the screen has to show for a state, and what is wrong with a picture that does not."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from interfaces.serialization import JsonObject

WIDTH, HEIGHT = 240, 160
TILE, SIDE = 20, 8
NEXT_AT = (190, 60)
PICTURE_BYTES = WIDTH * HEIGHT * 3
FLAT = bytes(v & 0xF8 for v in range(256))
"""The console has 5 bits a colour. How they become 8 is the emulator's choice, so only those 5 count."""

NAMES = ["grass", "a wall", "water", "the pen", "the carrot", *(f"sheep {n}" for n in range(1, 21))]
NAMES += ["the won sign", "the lost sign", "black"]
GRASS, WALL, WATER, PEN, CARROT, WON, LOST, BLACK = 0, 1, 2, 3, 4, 25, 26, 27
GROUND = {".": GRASS, "#": WALL, "~": WATER, "P": PEN}


def load_tiles(file: Path) -> list[bytes]:
    """Each tile as 20 by 20 RGB pixels, and black at the end."""
    data = file.read_bytes()
    pixels = bytearray()
    for i in range(0, len(data), 2):
        value = int.from_bytes(data[i : i + 2], "little")
        pixels += bytes(((value >> shift) & 31) << 3 for shift in (0, 5, 10))
    size = TILE * TILE * 3
    return [bytes(pixels[i : i + size]) for i in range(0, len(pixels), size)] + [bytes(size)]


def expected(state: JsonObject) -> Iterator[tuple[str, tuple[int, int], int]]:
    """Where each tile goes, in words and in pixels, and which one it is."""
    grid, sheep = state["grid"], {(x, y): value for x, y, value in state["sheep"]}
    for y in range(SIDE):
        for x in range(SIDE):
            if y >= len(grid) or x >= len(grid[0]):
                tile = BLACK
            elif [x, y] in state["players"]:
                tile = CARROT
            elif (x, y) in sheep:
                tile = CARROT + sheep[x, y]
            else:
                tile = GROUND[grid[y][x]]
            yield f"column {x + 1}, row {y + 1}", (x * TILE, y * TILE), tile
    needed = state["next_needed"]
    sign = {"won": WON, "lost": LOST}.get(state["status"], CARROT + needed if needed else PEN)
    yield "the next box", NEXT_AT, sign


def cut(picture: bytes, at: tuple[int, int]) -> bytes:
    x, y = at
    starts = (((y + row) * WIDTH + x) * 3 for row in range(TILE))
    return b"".join(picture[start : start + TILE * 3] for start in starts)


def problem(picture: bytes, state: JsonObject, tiles: list[bytes]) -> str:
    """The first place that is wrong, or nothing."""
    flat = picture.translate(FLAT)
    for where, at, tile in expected(state):
        shown = cut(flat, at)
        if shown != tiles[tile]:
            name = NAMES[tiles.index(shown)] if shown in tiles else "something that is no tile"
            return f"{where} should show {NAMES[tile]} but shows {name}"
    return ""
