"""The words of the game as a picture, so that recorded runs can be watched like those of any other game."""

from __future__ import annotations

import io
import textwrap

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, MARGIN, SIZE, LINE = 960, 760, 24, 15, 20
PAPER, INK, QUIET = "#1d2a22", "#ece6d6", "#93a598"
SEASONS = {"SPRING": "#8fd694", "SUMMER": "#ffd166", "AUTUMN": "#f4894f", "WINTER": "#9cd3f5"}


def render_png(text: str) -> bytes:
    picture = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = ImageDraw.Draw(picture)
    font = ImageFont.load_default(SIZE)
    y, listed = MARGIN, False
    for line in text.split("\n"):
        listed |= line == "Pick one:"
        colour = next(
            (c for name, c in SEASONS.items() if f"season is {name}" in line), QUIET if listed else INK
        )
        for part in textwrap.wrap(line, 118, subsequent_indent="      ") or [""]:
            if y > HEIGHT - MARGIN - LINE:
                break
            draw.text((MARGIN, y), part, colour, font)
            y += LINE
    out = io.BytesIO()
    # Few colours are enough for words, and a run has hundreds of these.
    picture.quantize(16).save(out, "PNG")
    return out.getvalue()
