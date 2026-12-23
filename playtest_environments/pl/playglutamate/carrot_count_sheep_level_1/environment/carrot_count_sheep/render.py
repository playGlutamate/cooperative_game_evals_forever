"""Draws a state with the game's own sprites. Needs Pillow; never changes game state."""

from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops

from interfaces.serialization import JsonObject

ASSETS = Path(__file__).resolve().parent.parent / "assets"
TILE = 96
GRASS = (58, 122, 62)
WATER = (70, 130, 200)
# Player 0 keeps the original colours. The rest are recoloured copies of the same sprite.
PLAYER_TINTS: tuple[tuple[int, int, int] | None, ...] = (
    None,
    (90, 140, 255),
    (255, 105, 180),
    (190, 110, 255),
)


@lru_cache
def _sprite(name: str, box: tuple[int, int, int, int]) -> Image.Image:
    with Image.open(ASSETS / name) as sheet:
        return sheet.convert("RGBA").crop(box).resize((TILE, TILE), Image.Resampling.NEAREST)


@lru_cache
def carrot(player: int) -> Image.Image:
    sprite = _sprite("carrot_idle.png", (0, 0, 64, 64))
    tint = PLAYER_TINTS[player]
    if tint is None:
        return sprite
    grey = sprite.convert("L").point(lambda v: min(255, int(v * 1.4)))
    colour = Image.merge("RGB", [ImageChops.multiply(grey, Image.new("L", grey.size, c)) for c in tint])
    colour.putalpha(sprite.getchannel("A"))
    return colour


def digit(value: int) -> Image.Image:
    cell = 2 * value - 1
    x, y = (cell % 4) * 128, (cell // 4) * 128
    return _sprite("sheep_digits.png", (x, y, x + 128, y + 128))


def draw(state: JsonObject) -> Image.Image:
    grid = state["grid"]
    canvas = Image.new("RGBA", (len(grid[0]) * TILE, len(grid) * TILE), (*GRASS, 255))
    for y, row in enumerate(grid):
        for x, cell in enumerate(row):
            at = (x * TILE, y * TILE)
            if cell == "~":
                canvas.paste((*WATER, 255), (*at, at[0] + TILE, at[1] + TILE))
            elif cell == "#":
                canvas.alpha_composite(_sprite("brick_wall.png", (0, 0, 128, 128)), at)
            elif cell == "P":
                canvas.alpha_composite(_sprite("put_here.png", (0, 0, 128, 128)), at)
    for x, y, value in state["sheep"]:
        at = (x * TILE, y * TILE)
        canvas.alpha_composite(_sprite("sheep_idle.png", (0, 0, 128, 128)), at)
        for i, char in enumerate(str(value)):
            if char != "0":
                shift = int((i - (len(str(value)) - 1) / 2) * TILE / 4)
                spot = (max(0, at[0] + shift), at[1])
                canvas.alpha_composite(digit(int(char)), spot)
    for player, (x, y) in enumerate(state["players"]):
        canvas.alpha_composite(carrot(player), (x * TILE, y * TILE))
    return canvas


def render_png(state: JsonObject) -> bytes:
    out = io.BytesIO()
    draw(state).convert("RGB").save(out, "PNG")
    return out.getvalue()
