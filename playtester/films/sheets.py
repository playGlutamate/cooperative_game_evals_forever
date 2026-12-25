"""Contact sheets: many pictures of a film on one, each with its number and its time."""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from playtester.errors import PlaytesterError
from playtester.films.facts import Sheet, Tile
from playtester.films.media import Film, open_film, pictures_at

EVERY = 0.5
MOST_TILES = 96  # by itself. Who names the times may have more
GAP = 8
PAPER = (24, 24, 24)
INK = (255, 255, 255)


def even_times(seconds: float, every: float = EVERY) -> list[float]:
    """One picture every half second, or less often in a long film, and always the last one."""
    step = max(every, seconds / (MOST_TILES - 1))
    times = [n * step for n in range(math.ceil(seconds / step))]
    return [*times, seconds]


def _columns(film: Film, tiles: int, longest: int, label: int) -> tuple[int, tuple[int, int]]:
    """How many tiles stand side by side, and how large each is, so that they are as large as can be."""
    best = (1, (1, 1))
    for columns in range(1, tiles + 1):
        rows = math.ceil(tiles / columns)
        wide = (longest - GAP * (columns + 1)) / columns
        high = (longest - GAP * (rows + 1)) / rows - label
        shrink = min(wide / film.width, high / film.height, 1.0)
        size = (int(film.width * shrink), int(film.height * shrink))
        if min(size) > 0 and size[0] > best[1][0]:
            best = (columns, size)
    return best


def write(
    path: Path,
    folder: Path,
    *,
    times: Sequence[float] | None = None,
    per_sheet: int = 6,
    longest: int = 1280,
    prefix: str = "sheet",
) -> tuple[Sheet, ...]:
    """Writes `<prefix>-1.jpg` and so on. Nothing on them says which film it is.

    A tile shows the picture that is nearest to the time asked for. `Tile.at` is the time of that picture, and
    the same number, with two decimals, stands above it.
    """
    if per_sheet < 1 or longest < 64:
        raise PlaytesterError("a sheet needs at least 1 tile and 64 pixels")
    film = open_film(path)
    wanted = even_times(film.seconds) if times is None else times
    last = max(0, round(film.seconds * film.looks) - 1)
    numbers = sorted({min(last, max(0, round(at * film.looks))) for at in wanted})
    if not numbers:
        return ()
    label = max(14, longest // 48)
    font = ImageFont.load_default(label * 0.8)
    columns, size = _columns(film, min(per_sheet, len(numbers)), longest, label)
    folder.mkdir(parents=True, exist_ok=True)
    taken = list(zip(numbers, pictures_at(film, numbers, size), strict=False))
    sheets: list[Sheet] = []
    for first in range(0, len(taken), per_sheet):
        group = taken[first : first + per_sheet]
        rows = math.ceil(len(group) / columns)
        across = min(columns, len(group))
        page = Image.new(
            "RGB", (across * (size[0] + GAP) + GAP, rows * (size[1] + label + GAP) + GAP), PAPER
        )  # fmt: skip
        draw = ImageDraw.Draw(page)
        tiles = []
        for place, (number, picture) in enumerate(group):
            tile = Tile(first + place + 1, round(number / film.looks, 2))
            row, column = divmod(place, columns)
            x, y = GAP + column * (size[0] + GAP), GAP + row * (size[1] + label + GAP)
            draw.text((x, y), f"#{tile.number}  {tile.at:.2f} s", fill=INK, font=font)
            page.paste(picture, (x, y + label))
            tiles.append(tile)
        file = f"{prefix}-{len(sheets) + 1}.jpg"
        page.save(folder / file, quality=90)
        sheets.append(Sheet(file, tuple(tiles)))
    return tuple(sheets)
