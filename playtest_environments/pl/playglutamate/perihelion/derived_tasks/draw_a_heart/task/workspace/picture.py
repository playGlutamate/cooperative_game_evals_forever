"""The drawing as the game shows it, with what is left of the heart as faint dots."""

from __future__ import annotations

from math import hypot

from measure import Drawing, outline
from perihelion.physics import Flight
from perihelion.render import scene
from PIL import Image, ImageDraw

SIZE = (960, 540)
DOTS = (190, 96, 140)


def picture(drawing: Drawing, flight: Flight, step: int | None = None) -> Image.Image:
    shown = scene(drawing.level, [flight], step)
    pen = ImageDraw.Draw(shown)
    drawn = flight.path[: None if step is None else step + 1 : 4]
    for x, y in outline()[::12]:
        if any(hypot(x - a, y - b) < 12 for a, b in drawn):
            continue  # The trail is there already.
        pen.ellipse((x - 2, y - 2, x + 2, y + 2), fill=DOTS)
    return shown.resize(SIZE, Image.Resampling.LANCZOS)
