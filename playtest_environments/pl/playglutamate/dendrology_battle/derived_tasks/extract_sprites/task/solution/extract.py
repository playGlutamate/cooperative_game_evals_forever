"""Find the battle sprites in the ROM: extract.py ROM OUTPUT_FOLDER

A 64x64 sprite with 16 colours is 64 tiles of 32 bytes, 2048 in all, and its palette is 32 bytes. A game with
several such sprites keeps a table of pointers to them. So look for three neighbouring pointers: two to
pictures that lie exactly one picture apart, and one to something that can be a palette. Only two places in
this ROM fit. The pictures show that the table holds the pine first, and each front before its back.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

from PIL import Image

ROM_START = 0x0800_0000
TILE_BYTES, TILES_PER_ROW, SIZE = 32, 8, 64
SPRITE_BYTES = TILE_BYTES * TILES_PER_ROW**2
PALETTE = struct.Struct("<16H")
FEWEST_COLOURS = 8
NAMES = ("white_pine", "ginkgo")


def palette_at(rom: bytes, offset: int) -> tuple[int, ...] | None:
    """The 16 colours there, or None if they are no palette: colours have 15 bits, and art uses many."""
    if offset + PALETTE.size > len(rom):
        return None
    colours = PALETTE.unpack_from(rom, offset)
    return colours if max(colours) < 1 << 15 and len(set(colours)) >= FEWEST_COLOURS else None


def find_table(rom: bytes) -> list[tuple[int, int, int]]:
    """File offsets of (front, back, palette) for every tree, in the order of the table."""
    words = [word - ROM_START for (word,) in struct.iter_unpack("<I", rom[: len(rom) & ~3])]
    found = []
    for front, back, palette in zip(words, words[1:], words[2:], strict=False):
        if abs(front - back) != SPRITE_BYTES or front % 4 or palette % 2:
            continue
        if min(front, back, palette) < 0 or max(front, back) + SPRITE_BYTES > len(rom):
            continue
        if palette_at(rom, palette):
            found.append((front, back, palette))
    return found


def rgba(colour: int) -> tuple[int, int, int, int]:
    red, green, blue = (colour >> shift & 31 for shift in (0, 5, 10))
    return (red << 3 | red >> 2, green << 3 | green >> 2, blue << 3 | blue >> 2, 255)


def decode(tiles: bytes, colours: tuple[int, ...]) -> Image.Image:
    """Tiles run left to right, then down. In a tile each byte is two pixels, the left one in the low half."""
    image = Image.new("RGBA", (SIZE, SIZE))
    for index in range(SIZE * SIZE):
        tile, y, x = index // 64, index // 8 % 8, index % 8
        byte = tiles[index // 2]
        number = byte >> 4 if x % 2 else byte & 15
        if number:
            place = (tile % TILES_PER_ROW * 8 + x, tile // TILES_PER_ROW * 8 + y)
            image.putpixel(place, rgba(colours[number]))
    return image


def extract(rom: bytes) -> dict[str, Image.Image]:
    table = find_table(rom)
    if len(table) != len(NAMES):
        raise SystemExit(f"expected {len(NAMES)} trees, found {len(table)}")
    sprites = {}
    for name, (front, back, palette) in zip(NAMES, table, strict=True):
        colours = PALETTE.unpack_from(rom, palette)
        for view, start in (("front", front), ("back", back)):
            sprites[f"{name}_{view}"] = decode(rom[start : start + SPRITE_BYTES], colours)
    return sprites


def main() -> None:
    output = Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=True)
    for name, image in extract(Path(sys.argv[1]).read_bytes()).items():
        image.save(output / f"{name}.png")


if __name__ == "__main__":
    main()
