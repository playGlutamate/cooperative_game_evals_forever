"""Draws a board of square tiles with smooth edges and light, so that a small game can look good early.

    board = Board(7, 5, "#16233f")
    board.box(3, 2, 1, 1, "#1d2d4f")        # one whole tile: column 3, row 2
    board.glow(3, 2, 1.2, "#ffc861")        # light, added to what is there
    board.circle(3, 2, 0.3, "#ffc861")
    png = board.png()

Every position is the middle of a tile and every size is in tiles, so 3.5 lies between columns 3 and 4.
A colour is anything Pillow knows. With two more digits, as in `#00000060`, it is see-through.
`text` knows plain English letters, digits and signs only. Everything else becomes a crossed box.
"""

from __future__ import annotations

import io
from collections.abc import Iterable

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont

EDGE = 179
FINER = 2  # drawn this much larger and then shrunk, which makes the edges smooth


class Board:
    def __init__(self, width: int, height: int, colour: str, tile: int = 96) -> None:
        self._size = (width * tile, height * tile)
        self._tile = tile * FINER
        self._picture = Image.new("RGB", (width * self._tile, height * self._tile), colour)
        self._draw = ImageDraw.Draw(self._picture, "RGBA")

    def _at(self, x: float, y: float) -> tuple[float, float]:
        return (x + 0.5) * self._tile, (y + 0.5) * self._tile

    def oval(self, x: float, y: float, width: float, height: float, colour: str) -> None:
        corners = [self._at(x - width / 2, y - height / 2), self._at(x + width / 2, y + height / 2)]
        self._draw.ellipse(corners, colour)

    def circle(self, x: float, y: float, radius: float, colour: str) -> None:
        self.oval(x, y, 2 * radius, 2 * radius, colour)

    def box(self, x: float, y: float, width: float, height: float, colour: str, rounded: float = 0) -> None:
        left, top = self._at(x - width / 2, y - height / 2)
        right, bottom = self._at(x + width / 2, y + height / 2)
        self._draw.rounded_rectangle((left, top, right - 1, bottom - 1), rounded * self._tile, colour)

    def polygon(self, corners: Iterable[tuple[float, float]], colour: str) -> None:
        self._draw.polygon([self._at(x, y) for x, y in corners], colour)

    def text(self, x: float, y: float, words: str, size: float, colour: str) -> None:
        font = ImageFont.load_default(round(size * self._tile))
        self._draw.text(self._at(x, y), words, colour, font, anchor="mm")

    def glow(self, x: float, y: float, radius: float, colour: str) -> None:
        """Light that fades out at `radius`. Draw what shines after it."""
        reach = round(radius * self._tile)
        middle_x, middle_y = self._at(x, y)
        corner = (round(middle_x) - reach, round(middle_y) - reach)
        # Pillow's distance is 0 in the middle and EDGE in the middle of each side. The corners stay dark.
        distance = Image.radial_gradient("L").resize((2 * reach, 2 * reach))
        shine = [max(0.0, 1 - far / EDGE) ** 2 for far in range(256)]
        inks = ImageColor.getrgb(colour)[:3]
        light = Image.merge("RGB", [distance.point([round(s * ink) for s in shine]) for ink in inks])
        area = (*corner, corner[0] + 2 * reach, corner[1] + 2 * reach)
        self._picture.paste(ImageChops.add(self._picture.crop(area), light), corner)

    def png(self) -> bytes:
        out = io.BytesIO()
        self._picture.resize(self._size, Image.Resampling.LANCZOS).save(out, "PNG")
        return out.getvalue()
