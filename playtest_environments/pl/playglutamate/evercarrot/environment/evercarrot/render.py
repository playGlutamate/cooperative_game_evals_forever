"""Draws a field as a picture. The page draws its own, in `web/draw.js`."""

from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageDraw

from evercarrot.env import MOUTH
from evercarrot.field import SIZE, Numbers, colours

SOIL = (43, 29, 36)
CELL = 20  # pixels


def picture(field: Numbers, cell: int = CELL) -> Image.Image:
    shown = colours(field)
    mixed = shown[..., :3] * 255 + np.array(SOIL) * (1 - shown[..., 3:])
    pixels = np.clip(np.floor(mixed + 0.5), 0, 255).astype(np.uint8)
    return Image.fromarray(pixels).resize((SIZE * cell, SIZE * cell), Image.Resampling.NEAREST)


def render_png(field: Numbers, mouth: tuple[int, int] | None = None) -> bytes:
    image = picture(field)
    if mouth:
        x, y = ((place + 0.5) * CELL for place in mouth)
        reach = MOUTH * CELL
        ImageDraw.Draw(image).ellipse((x - reach, y - reach, x + reach, y + reach), outline=(255, 244, 214))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()
