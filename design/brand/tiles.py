"""Make the pictures of the game wall on top of the main README: moving, with the game's name below.

uv run python design/brand/tiles.py [name ...]

To add your game, add a line to TILES: its name, a recording in docs/media, and the 3:2 part of it to show.
A part that is taller than the recording gets dark bands above and below.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import NamedTuple

from PIL import Image, ImageDraw, ImageFont

MEDIA = Path(__file__).resolve().parents[2] / "docs" / "media"
WIDTH = 480
HEIGHT = 320
STRIP = 48
BAND = (11, 13, 18)
PAPER = (251, 248, 239)
GOLD = (255, 210, 63)


class Tile(NamedTuple):
    title: str
    recording: str
    part: tuple[int, int, int, int]  # left, top, right, bottom
    pixel_art: bool = False  # keeps hard edges and exact colours
    first: int = 0  # the first and last picture of the recording to use
    last: int | None = None
    every: int = 1  # 2 drops every other picture, for a long recording


TILES = {
    "carrot_count_sheep": Tile("Carrot Count Sheep", "four_carrots.gif", (0, 48, 384, 304), pixel_art=True),
    "dendrology_battle": Tile("Dendrology Battle", "pine_vs_ginkgo.gif", (0, 0, 480, 320), pixel_art=True),
    "deeproot": Tile("Deeproot", "deeproot_win.webp", (0, 0, 540, 360), every=2),
    "hush": Tile("HUSH", "hush.webp", (0, 0, 720, 480)),
    "perihelion": Tile("Perihelion", "draw_a_heart.gif", (0, 0, 600, 400)),
    "neapholm": Tile("Neapholm", "neapholm.webp", (0, 0, 720, 480)),
    "wickerwood": Tile("Wickerwood", "wickerwood_learning.webp", (422, 40, 734, 248), first=20, last=37),
}


def make(name: str) -> None:
    tile = TILES[name]
    left, top, right, bottom = tile.part
    scale = Image.Resampling.NEAREST if tile.pixel_art else Image.Resampling.LANCZOS
    font = ImageFont.load_default(30)
    pictures: list[Image.Image] = []
    times: list[int] = []
    with Image.open(MEDIA / tile.recording) as recording:
        last = getattr(recording, "n_frames", 1) - 1 if tile.last is None else tile.last
        for number in range(tile.first, last + 1):
            recording.seek(number)
            frame = recording.convert("RGB")  # also loads the frame, and only then is its duration known
            time = int(recording.info["duration"])
            if (number - tile.first) % tile.every:
                times[-1] += time
                continue
            part = Image.new("RGB", (right - left, bottom - top), BAND)
            part.paste(frame, (-left, -top))
            picture = Image.new("RGB", (WIDTH, HEIGHT + STRIP), BAND)
            picture.paste(part.resize((WIDTH, HEIGHT), scale))
            ImageDraw.Draw(picture).text(
                (WIDTH // 2, HEIGHT + STRIP // 2), tile.title, PAPER, font, anchor="mm"
            )
            pictures.append(picture)
            times.append(time)
    out = MEDIA / "games" / f"{name}.webp"
    out.parent.mkdir(exist_ok=True)
    quality = 100 if tile.pixel_art else 30
    pictures[0].save(
        out,
        save_all=True,
        append_images=pictures[1:],
        duration=times,
        lossless=tile.pixel_art,
        quality=quality,
        method=6,
    )
    print(f"{out.relative_to(MEDIA.parents[1])}  {out.stat().st_size // 1024} KB")


def make_worm() -> None:
    """The clip beside "Try it": one real training, cropped to its title and the two worms."""
    pictures: list[Image.Image] = []
    times: list[int] = []
    with Image.open(MEDIA / "teach_a_worm.webp") as recording:
        for number in range(getattr(recording, "n_frames", 1)):
            recording.seek(number)
            frame = recording.convert("RGB")
            time = int(recording.info["duration"])
            if number % 2:
                times[-1] += time
                continue
            pictures.append(frame.crop((0, 0, 800, 316)).resize((600, 237), Image.Resampling.LANCZOS))
            times.append(time)
    out = MEDIA / "games" / "teach_a_worm.webp"
    pictures[0].save(out, save_all=True, append_images=pictures[1:], duration=times, quality=35, method=6)
    print(f"{out.relative_to(MEDIA.parents[1])}  {out.stat().st_size // 1024} KB")


def make_empty() -> None:
    """The free place at the end of the wall, as wide as two tiles and the gap between them."""
    width, height, scale = 967, HEIGHT + STRIP, 3
    big = Image.new("RGB", (width * scale, height * scale), BAND)
    draw = ImageDraw.Draw(big)
    for i in range(0, width * scale, 40 * scale):  # the checkered field of the banner
        for j in range(0, height * scale, 40 * scale):
            if (i + j) // (40 * scale) % 2:
                draw.rectangle((i, j, i + 40 * scale - 1, j + 40 * scale - 1), (17, 27, 24))
    left, top, right, bottom = (v * scale for v in (24, 24, width - 24, height - 24))
    dash, line = 18 * scale, 3 * scale
    for x in range(left, right, 2 * dash):
        for y in (top, bottom):
            draw.line((x, y, min(x + dash, right), y), GOLD, line)
    for y in range(top, bottom, 2 * dash):
        for x in (left, right):
            draw.line((x, y, x, min(y + dash, bottom)), GOLD, line)
    middle = width * scale // 2
    draw.text((middle, 160 * scale), "Your game here", PAPER, ImageFont.load_default(72 * scale), anchor="mm")
    draw.text(
        (middle, 232 * scale), "One level is enough", GOLD, ImageFont.load_default(34 * scale), anchor="mm"
    )
    out = MEDIA / "games" / "your_game.webp"
    big.resize((width, height), Image.Resampling.LANCZOS).save(out, quality=85)
    print(f"{out.relative_to(MEDIA.parents[1])}  {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    for chosen in sys.argv[1:] or TILES:
        make(chosen)
    if not sys.argv[1:]:
        make_empty()
        make_worm()
