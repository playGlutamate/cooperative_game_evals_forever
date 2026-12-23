"""Draws the island with Pillow, for replays and for agents that look at pictures."""

from __future__ import annotations

import io

from PIL import Image, ImageChops, ImageDraw, ImageFont

from .engine import GOAL, NIGHTS, Island
from .scene import BELOW_TIDE, DAY_SEA, HEIGHT, WIDTH, Scene, paint

SMOOTH = 2
BAR = 96
INK, PAPER, FAINT, SEA, WARN = (28, 44, 56), (247, 241, 226), (120, 128, 126), (86, 158, 170), (208, 84, 62)


def _glow(size: int, colour: tuple[int, int, int], strength: float) -> Image.Image:
    light = Image.radial_gradient("L").resize((size, size))
    # The gradient is dark in the middle and reaches its brightest on the circle that touches the edges.
    fade = light.point([round(255 * strength * max(0.0, 1 - v / 180) ** 2.2) for v in range(256)])
    return Image.merge("RGB", [fade.point([v * c // 255 for v in range(256)]) for c in colour])


def draw_scene(scene: Scene) -> Image.Image:
    image = Image.new("RGB", (WIDTH * SMOOTH, HEIGHT * SMOOTH), (24, 78, 104))
    pen = ImageDraw.Draw(image, "RGBA")
    for _, colour, alpha, points in scene.shapes:
        pen.polygon([(x * SMOOTH, y * SMOOTH) for x, y in points], fill=(*colour, round(255 * alpha)))
    image = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    if scene.glows:
        light = Image.new("RGB", image.size)
        for (x, y), radius, colour, strength in scene.glows:
            spot = _glow(round(radius * 2), colour, strength)
            box = (round(x - radius), round(y - radius))
            layer = Image.new("RGB", image.size)
            layer.paste(spot, box)
            light = ImageChops.add(light, layer)
        image = ImageChops.screen(image, light)
    return image


def draw_island(island: Island, sea: float | None = None, dusk: float = 0.0, ships: int = 0) -> Image.Image:
    """The island over a strip with the stores and the tide table."""
    out = Image.new("RGB", (WIDTH, HEIGHT + BAR), PAPER)
    out.paste(draw_scene(paint(island, DAY_SEA if sea is None else sea, dusk, ships)), (0, 0))
    pen = ImageDraw.Draw(out)
    small, large = ImageFont.load_default(17), ImageFont.load_default(34)
    facts = [
        ("day", f"{min(island.night + 1, NIGHTS)}/{NIGHTS}"),
        ("people", f"{island.hands}/{GOAL}"),
        ("food", str(island.food)),
        ("timber", str(island.timber)),
        ("stone", str(island.stone)),
        ("ships", str(island.ships)),
    ]
    for i, (label, value) in enumerate(facts):
        x = (28, 134, 252, 346, 440, 534)[i]
        pen.text((x, HEIGHT + 14), label, font=small, fill=FAINT)
        pen.text((x, HEIGHT + 36), value, font=large, fill=INK)
    left, foot = 640, HEIGHT + BAR - 14
    for i, night in enumerate(island.nights):
        x, high = left + i * 22, night.tide * 14
        now = i == island.night
        fill = WARN if now else SEA if i > island.night else (206, 208, 198)
        pen.rounded_rectangle((x, foot - high, x + 15, foot), 3, fill=fill)
        if night.gale:
            pen.ellipse((x + 5, foot - high - 10, x + 10, foot - high - 5), fill=INK)
    return out


def draw_png(island: Island) -> bytes:
    out = io.BytesIO()
    draw_island(island).save(out, "PNG")
    return out.getvalue()


def night_sea(tide: int) -> float:
    """How high the water stands at the top of this tide."""
    return tide - BELOW_TIDE
