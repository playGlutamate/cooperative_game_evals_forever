"""Redraw the game's first picture from the bytes of its ROM. Nothing of the ROM is executed.

The offsets were found in the ROM. The positions, and the numbers in the text, were measured on the running
game. They hold only for the ROM that `rom.sha256` names.
"""

from __future__ import annotations

import struct
import sys
from collections.abc import Sequence
from pathlib import Path

from PIL import Image

WIDTH, HEIGHT = 240, 160

# 16 colours of 15 bits each
MEADOW_COLOURS, INTERFACE_COLOURS = 0x123EE, 0x99E4
PINE_COLOURS, GINKGO_COLOURS = 0x1798C, 0x1696C
# Tiles of 8x8 pixels, 4 bits a pixel. The map has 30x20 tile numbers.
MEADOW_MAP, MEADOW_TILES = 0x12560, 0x12A10
PINE_TILES, GINKGO_TILES = 0x179AC, 0x1718C
# 30 bytes a character: how far to move on, then 14 rows of 16 pixels, 1 bit each
FONT = 0x9A04
# Sap drops: 9 rows of 8 pixels, 1 bit each
DROP, DROP_HOLLOW = 0xA934, 0xA928

CLEAR, INK, PAPER, SHADE, SOFT, SHINE, GREY, SHADOW, GREEN, WOOD, TEAL = 0, 1, 2, 3, 4, 5, 7, 8, 10, 13, 14
SAP_SLOTS = 5
BADGE_1, BADGE_2, LEAF = "\x11", "\x12", "\x02"

type Colour = tuple[int, int, int]
type Rows = list[list[int]]


class Rom:
    def __init__(self, data: bytes) -> None:
        self._data = data

    def words(self, offset: int, count: int) -> tuple[int, ...]:
        return struct.unpack_from(f"<{count}H", self._data, offset)

    def colours(self, offset: int) -> list[Colour]:
        """Red is in the low bits. Each 5-bit channel v becomes 8 bits: (v << 3) | (v >> 2)."""
        channels = [[word >> shift & 31 for shift in (0, 5, 10)] for word in self.words(offset, 16)]
        return [(r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2) for r, g, b in channels]

    def tiles(self, offset: int, numbers: Sequence[int], columns: int) -> Rows:
        """Colour numbers of a block of tiles. The left pixel of a pair is in the low half of its byte."""

        def pixel(x: int, y: int) -> int:
            tile = numbers[y // 8 * columns + x // 8]
            pair = self._data[offset + 32 * tile + y % 8 * 4 + x % 8 // 2]
            return pair >> 4 if x % 2 else pair & 15

        return [[pixel(x, y) for x in range(8 * columns)] for y in range(8 * len(numbers) // columns)]

    def character(self, code: int) -> tuple[int, Rows]:
        """How far to move on after it, and its 14 rows of 16 bits with the leftmost pixel on top."""
        advance, *rows = self.words(FONT + 30 * code, 15)
        return advance, [[row >> (15 - i) & 1 for i in range(advance)] for row in rows]

    def drop(self, offset: int) -> Rows:
        return [[row >> (7 - i) & 1 for i in range(8)] for row in self._data[offset : offset + 9]]


class Interface:
    """The layer with the signs and the text, as colour numbers. CLEAR shows what is behind it."""

    def __init__(self, rom: Rom) -> None:
        self._rom = rom
        self.pixels: Rows = [[CLEAR] * WIDTH for _ in range(HEIGHT)]

    def fill(self, x: int, y: int, width: int, height: int, colour: int) -> None:
        for row in self.pixels[y : y + height]:
            row[x : x + width] = [colour] * len(row[x : x + width])

    def stamp(self, x: int, y: int, shape: Rows, colour: int) -> None:
        for dy, row in enumerate(shape):
            for dx, bit in enumerate(row):
                if bit:
                    self.pixels[y + dy][x + dx] = colour

    def text(self, x: int, y: int, text: str, colour: int) -> None:
        for character in text:
            advance, shape = self._rom.character(ord(character))
            self.stamp(x, y, shape, colour)
            x += advance

    def sign(self, x: int, y: int, width: int, height: int) -> None:
        """A board with round corners, a dark line at its foot and a hard shadow to the lower right."""
        self.fill(x + 3, y + 3, width - 2, height - 2, SHADOW)
        self.fill(x + 1, y + 1, width - 1, height - 1, CLEAR)
        for colour, edge in ((INK, 0), (PAPER, 1)):
            self.fill(x + 1 + edge, y + 1, width - 2 - 2 * edge, height - 2, colour)
            self.fill(x + 2, y + edge, width - 4, height - 2 * edge, colour)
            self.fill(x + edge, y + 2, width - 2 * edge, height - 4, colour)
        self.fill(x + 2, y + height - 2, width - 4, 1, SHADE)

    def sap(self, x: int, y: int, full: int) -> None:
        drop, hollow = self._rom.drop(DROP), self._rom.drop(DROP_HOLLOW)
        for slot in range(SAP_SLOTS):
            self.stamp(x + 7 * slot, y, drop, TEAL if slot < full else GREY)
            if slot < full:
                self.fill(x + 7 * slot + 1, y + 5, 1, 1, SHINE)
            else:
                self.stamp(x + 7 * slot, y, hollow, PAPER)

    def full_bar(self, x: int, y: int, width: int) -> None:
        self.fill(x + 1, y, width - 2, 8, INK)
        self.fill(x, y + 1, width, 6, INK)
        self.fill(x + 1, y + 1, width - 2, 1, SHINE)
        self.fill(x + 1, y + 2, width - 2, 5, GREEN)


def interface(rom: Rom) -> Rows:
    layer = Interface(rom)
    for x in (103, 222):
        layer.fill(x, 0, 1, 5, SOFT)  # the strings it hangs from
    layer.sign(89, 5, 148, 31)
    layer.text(93, 8, "Ginkgo", INK)
    layer.text(200, 8, BADGE_1, TEAL)
    layer.text(211, 8, LEAF + "33", SOFT)
    layer.sap(92, 23, full=1)
    layer.full_bar(129, 24, 104)

    layer.sign(3, 75, 148, 31)
    for x in (19, 131):
        layer.fill(x, 107, 4, 5, WOOD)  # the posts it stands on
    layer.text(7, 78, "Eastern white pine", INK)
    layer.text(123, 78, BADGE_2, GREY)
    layer.text(134, 78, "28", SOFT)
    layer.sap(6, 93, full=1)
    layer.full_bar(43, 94, 44)
    layer.fill(89, 92, 58, 13, PAPER)  # the number's box covers part of the dark line
    layer.text(93, 92, "265/265", INK)

    layer.fill(0, 112, WIDTH, 48, PAPER)
    layer.fill(0, 112, WIDTH, 1, INK)
    layer.fill(0, 113, WIDTH, 1, SOFT)
    for x in range(5, WIDTH, 10):
        layer.fill(x, 115, 3, 3, SOFT)
        layer.fill(x + 1, 116, 1, 1, INK)
    for y in (134, 150):
        layer.fill(8, y, 224, 1, SHADE)
    layer.text(10, 122, "Eastern white pine against Ginkgo!", INK)
    return layer.pixels


def draw(rom: Rom) -> Image.Image:
    picture = Image.new("RGB", (WIDTH, HEIGHT))

    def layer(x: int, y: int, rows: Rows, colours: list[Colour]) -> None:
        for dy, row in enumerate(rows):
            for dx, number in enumerate(row):
                if number != CLEAR:
                    picture.putpixel((x + dx, y + dy), colours[number])

    layer(0, 0, rom.tiles(MEADOW_TILES, rom.words(MEADOW_MAP, 600), 30), rom.colours(MEADOW_COLOURS))
    layer(152, 53, rom.tiles(PINE_TILES, range(64), 8), rom.colours(PINE_COLOURS))
    layer(24, 8, rom.tiles(GINKGO_TILES, range(64), 8), rom.colours(GINKGO_COLOURS))
    layer(0, 0, interface(rom), rom.colours(INTERFACE_COLOURS))
    return picture


def main(rom_path: str, output: str) -> None:
    draw(Rom(Path(rom_path).read_bytes())).save(output)


if __name__ == "__main__":
    main(*sys.argv[1:])
