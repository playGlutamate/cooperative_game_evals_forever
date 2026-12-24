"""What happens to a picture on its way from the game to a player and into the report."""

from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

from playtester.agents.interface import Picture

MOST_PIXELS = 1280  # longest side that a player gets. A larger one costs more and is shrunk by servers anyway
THUMB = 32
FEW_COLOURS = 64
SAME = 16  # of 255: how much a cell of two thumbnails may differ, if the pictures look the same

# How the three kinds of colour blindness see red, green and blue (Machado, Oliveira and Fernandes 2009,
# full severity). An approximation: the paper's values are for linear light, and are used so here.
COLOUR_BLIND: dict[str, tuple[float, ...]] = {
    "protanopia": (
        0.152286, 1.052583, -0.204868,
        0.114503, 0.786281, 0.099216,
        -0.003882, -0.048116, 1.051998,
    ),
    "deuteranopia": (
        0.367322, 0.860646, -0.227968,
        0.280085, 0.672501, 0.047413,
        -0.011820, 0.042940, 0.968881,
    ),
    "tritanopia": (
        1.255528, -0.076749, -0.178779,
        -0.078411, 0.930809, 0.147602,
        0.004733, 0.691367, 0.303900,
    ),
}  # fmt: skip


@dataclass(frozen=True, slots=True)
class Seen:
    """A picture as a player gets it, and how much smaller it is than the game's own."""

    picture: Picture
    size: tuple[int, int]
    shrunk_x: float
    shrunk_y: float
    thumb: bytes


def _linear(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _shown(value: float) -> int:
    c = min(max(value, 0.0), 1.0)
    return round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055))


_TO_LINEAR = [round(_linear(v) * 255) for v in range(256)]
_TO_SHOWN = [_shown(v / 255) for v in range(256)]


def as_seen_by(image: Image.Image, blindness: str) -> Image.Image:
    m = COLOUR_BLIND[blindness]
    matrix = (m[0], m[1], m[2], 0.0, m[3], m[4], m[5], 0.0, m[6], m[7], m[8], 0.0)
    linear = image.convert("RGB").point(_TO_LINEAR * 3)
    return linear.convert("RGB", matrix).point(_TO_SHOWN * 3)


def prepare(data: bytes, *, blindness: str | None = None, longest: int = MOST_PIXELS) -> Seen | None:
    """None if the game sent something that is not a picture."""
    try:
        with Image.open(io.BytesIO(data)) as opened:
            opened.load()
            kind = opened.format
            image = opened.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None
    width, height = image.size
    thumb = image.convert("L").resize((THUMB, THUMB), Image.Resampling.BOX).tobytes()
    untouched = kind in ("PNG", "JPEG") and blindness is None
    if max(width, height) > longest:
        image.thumbnail((longest, longest), Image.Resampling.LANCZOS)
        untouched = False
    if untouched:
        picture = Picture(data, "image/png" if kind == "PNG" else "image/jpeg")
    else:
        if blindness:
            image = as_seen_by(image, blindness)
        out = io.BytesIO()
        image.save(out, "PNG")
        picture = Picture(out.getvalue())
    return Seen(picture, image.size, width / image.width, height / image.height, thumb)


def alike(a: bytes, b: bytes) -> bool:
    """Whether no part of the picture has changed. A small hero that has moved is a change, noise is not."""
    return a == b or all(abs(x - y) <= SAME for x, y in zip(a, b, strict=True))


def for_report(data: bytes, longest: int = 960) -> Picture | None:
    """A small copy, so that a whole session still fits into one page that can be mailed."""
    try:
        with Image.open(io.BytesIO(data)) as opened:
            image = opened.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None
    # Pixel art is small and sharp as a PNG, and a 3D scene is small as a JPEG.
    few_colours = image.getcolors(FEW_COLOURS) is not None
    image.thumbnail((longest, longest), Image.Resampling.BICUBIC)
    out = io.BytesIO()
    if few_colours:
        image.save(out, "PNG")
        return Picture(out.getvalue())
    image.save(out, "JPEG", quality=80)
    return Picture(out.getvalue(), "image/jpeg")
