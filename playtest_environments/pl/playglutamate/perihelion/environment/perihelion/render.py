"""Draws the game with Pillow. Every picture here is made by code: there are no image files to license."""

from __future__ import annotations

import io
import random
from collections.abc import Sequence
from functools import lru_cache
from itertools import pairwise
from math import hypot, sqrt

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from interfaces.serialization import JsonObject
from perihelion.env import LEVELS, flight
from perihelion.physics import HEIGHT, STEPS_PER_SECOND, WIDTH, Flight, Level, places_at, unit_vector

type Colour = tuple[int, int, int]
type Point = tuple[float, float]

SIZE = (int(WIDTH), int(HEIGHT))
OUTPUT = (960, 540)
NIGHT: Colour = (7, 8, 22)
INK: Colour = (226, 232, 255)
QUIET: Colour = (128, 138, 178)
WAITING: Colour = (150, 166, 235)
THREADED: Colour = (255, 206, 110)
# Trail colours from slow to fast.
SPEEDS: tuple[tuple[float, Colour], ...] = (
    (80, (92, 84, 255)),
    (220, (64, 178, 255)),
    (360, (120, 255, 226)),
    (500, (255, 226, 130)),
    (700, (255, 132, 92)),
)
# Dark band, light band, atmosphere.
LOOKS: dict[str, tuple[Colour, Colour, Colour]] = {
    "ember": ((158, 46, 50), (255, 158, 92), (255, 110, 80)),
    "tide": ((18, 74, 140), (96, 214, 226), (70, 170, 255)),
    "rose": ((128, 40, 116), (255, 150, 186), (255, 90, 170)),
    "gold": ((176, 92, 34), (255, 222, 142), (255, 180, 80)),
    "moss": ((34, 96, 84), (166, 226, 150), (110, 230, 160)),
    "dark": ((8, 8, 16), (34, 34, 58), (150, 120, 255)),
    "frost": ((74, 92, 168), (226, 240, 255), (150, 180, 255)),
}
NEBULA: dict[str, tuple[Colour, Colour]] = {
    "1_first_light": ((92, 30, 62), (22, 40, 104)),
    "2_figure_eight": ((26, 70, 122), (92, 28, 104)),
    "dark_planet": ((44, 30, 96), (14, 60, 92)),
    "3_clockwork": ((108, 56, 32), (18, 74, 96)),
}


def mix(a: Colour, b: Colour, t: float) -> Colour:
    t = min(1.0, max(0.0, t))
    return (round(a[0] + (b[0] - a[0]) * t), round(a[1] + (b[1] - a[1]) * t), round(a[2] + (b[2] - a[2]) * t))


def scale(colour: Colour, amount: float) -> Colour:
    return mix((0, 0, 0), colour, amount)


def speed_colour(speed: float) -> Colour:
    for (low, a), (high, b) in pairwise(SPEEDS):
        if speed <= high:
            return mix(a, b, (speed - low) / (high - low))
    return SPEEDS[-1][1]


def cloud(rng: random.Random, size: tuple[int, int]) -> Image.Image:
    """Smooth noise from 0 to 255: random dots at four sizes, each blown up and averaged with the last."""
    total = Image.new("L", size, 128)
    for cells in (32, 16, 8, 4):
        w, h = max(2, size[0] // (cells * 16)) + 1, max(2, size[1] // (cells * 16)) + 1
        dots = Image.new("L", (w, h))
        dots.putdata([rng.randrange(256) for _ in range(w * h)])
        total = Image.blend(total, dots.resize(size, Image.Resampling.BICUBIC), 0.42)
    return total


@lru_cache(maxsize=4)
def sky(name: str) -> Image.Image:
    """Nebula and stars, the same for every visit to a level."""
    rng = random.Random(name)
    picture = Image.new("RGB", SIZE, NIGHT)
    for colour in NEBULA.get(name, ((60, 40, 110), (20, 60, 100))):
        # Only the thick parts of the noise show, so most of the sky stays dark.
        mask = cloud(rng, SIZE).point([max(0, min(255, round((v - 122) * 2.1))) for v in range(256)])
        layer = Image.composite(Image.new("RGB", SIZE, colour), Image.new("RGB", SIZE), mask)
        picture = ImageChops.add(picture, layer.filter(ImageFilter.GaussianBlur(18)))
    stars = Image.new("RGB", SIZE)
    pen = ImageDraw.Draw(stars)
    for _ in range(620):
        x, y, size = rng.uniform(0, WIDTH), rng.uniform(0, HEIGHT), rng.random() ** 6 * 2.6 + 0.5
        tint = mix((170, 190, 255), (255, 232, 205), rng.random())
        pen.ellipse((x - size, y - size, x + size, y + size), fill=scale(tint, rng.uniform(0.25, 1.0)))
    picture = ImageChops.add(picture, stars)
    return ImageChops.add(picture, stars.filter(ImageFilter.GaussianBlur(3)))


@lru_cache(maxsize=32)
def planet(look: str, radius: int) -> Image.Image:
    """A banded ball lit from the upper left, with an atmosphere. RGBA, `radius * 4` wide."""
    dark, light, air = LOOKS[look]
    size = radius * 4
    middle = size / 2
    rng = random.Random(look)
    swirl = cloud(rng, (size * 2, size * 2)).crop((0, 0, size, size)).load()
    ball = Image.new("RGBA", (size, size))
    pixels = ball.load()
    assert swirl is not None and pixels is not None
    for row in range(size):
        for column in range(size):
            u, v = (column + 0.5 - middle) / radius, (row + 0.5 - middle) / radius
            square = u * u + v * v
            edge = (1.0 - sqrt(square)) * radius
            if edge <= -0.5:
                continue
            depth = sqrt(max(0.0, 1.0 - square))
            # Bands follow the tilted latitude and are pushed about by the noise.
            latitude = v * 0.94 + u * 0.34 + (float(swirl[column, row]) - 128.0) / 420.0
            wave = unit_vector(latitude * 620.0)[1] * 0.5 + unit_vector(latitude * 1510.0)[1] * 0.22 + 0.5
            sun = max(0.0, -0.58 * u - 0.55 * v + 0.6 * depth)
            colour = scale(mix(dark, light, wave), 0.10 + 1.02 * sun)
            rim = (1.0 - depth) ** 3 * (0.25 + 0.75 * sun)
            colour = mix(colour, air, rim)
            pixels[column, row] = (*colour, round(255 * min(1.0, edge + 0.5)))
    halo = Image.new("L", (size, size))
    reach = radius * 1.12
    box = (middle - reach, middle - reach, middle + reach, middle + reach)
    ImageDraw.Draw(halo).ellipse(box, fill=150)
    glow = Image.new("RGBA", (size, size), (*air, 0))
    glow.putalpha(halo.filter(ImageFilter.GaussianBlur(radius * 0.26)))
    return Image.alpha_composite(glow, ball)


def light_up(picture: Image.Image, light: Image.Image, blurs: tuple[tuple[float, float], ...]) -> Image.Image:
    """Adds a layer of light and blurred copies of it, each as (radius, strength)."""
    small = light.resize((SIZE[0] // 2, SIZE[1] // 2), Image.Resampling.BILINEAR)
    for radius, strength in blurs:
        glow = small.filter(ImageFilter.GaussianBlur(radius / 2)).resize(SIZE, Image.Resampling.BILINEAR)
        table = [min(255, round(v * strength)) for v in range(256)] * 3
        picture = ImageChops.add(picture, glow.point(table))
    return ImageChops.add(picture, light)


def draw_trail(pen: ImageDraw.ImageDraw, path: tuple[Point, ...], strength: float, width: int) -> None:
    stride = 3
    points = [*path[::stride], path[-1]] if len(path) > 1 else []
    for (x0, y0), (x1, y1) in pairwise(points):
        colour = scale(speed_colour(hypot(x1 - x0, y1 - y0) * STEPS_PER_SECOND / stride), strength)
        pen.line((x0, y0, x1, y1), fill=colour, width=width)
        r = width / 2 - 0.5
        pen.ellipse((x1 - r, y1 - r, x1 + r, y1 + r), fill=colour)


def draw_rings(pen: ImageDraw.ImageDraw, level: Level, threaded: set[int]) -> None:
    for number, ring in enumerate(level.rings):
        done = number in threaded
        colour, width = (THREADED, 7) if done else (WAITING, 4)
        for extra, amount in ((0, 1.0), (9, 0.35)):
            r = ring.radius + extra
            box = (ring.x - r, ring.y - r, ring.x + r, ring.y + r)
            pen.ellipse(box, outline=scale(colour, amount), width=width if extra == 0 else 2)


def draw_aim(pen: ImageDraw.ImageDraw, level: Level, angle: float, power: float) -> None:
    cos, sin = unit_vector(angle)
    x, y = level.start
    for dot in range(1, 9):
        reach = 26 + dot * (9 + power * 0.22)
        r = 4.6 - dot * 0.35
        cx, cy = x + cos * reach, y - sin * reach
        pen.ellipse((cx - r, cy - r, cx + r, cy + r), fill=scale(INK, 1.0 - dot * 0.09))


def draw_comet(pen: ImageDraw.ImageDraw, x: float, y: float) -> None:
    for r, colour in ((13, (70, 110, 200)), (9, (170, 215, 255)), (6, (255, 255, 255))):
        pen.ellipse((x - r, y - r, x + r, y + r), fill=colour)


def draw_words(picture: Image.Image, state: JsonObject, level: Level, threaded: int) -> None:
    pen = ImageDraw.Draw(picture)
    big, small = ImageFont.load_default(38), ImageFont.load_default(22)
    count = sum(1 for launch in state["launches"] if launch["level"] == state["level"])
    pen.text((40, 30), level.title, fill=INK, font=big)
    pen.text((42, 78), f"Level {state['level']} of {len(LEVELS)}   Launch {count}", fill=QUIET, font=small)
    rings = f"{threaded} / {len(level.rings)} rings"
    pen.text((WIDTH - 40, HEIGHT - 62), rings, fill=THREADED if threaded else INK, font=big, anchor="rs")
    aim = f"{state['angle']:g}° at power {state['power']:g}"
    pen.text((WIDTH - 42, HEIGHT - 32), aim, fill=QUIET, font=small, anchor="rs")


def threaded_by(last: Flight | None, now: int) -> set[int]:
    return {number for number, when in last.rings if when <= now} if last else set()


def scene(
    level: Level, flights: Sequence[Flight], now: int | None = None, aim: tuple[float, float] = (0.0, 0.0)
) -> Image.Image:
    """A level without words: the last flight up to step `now`, and up to four before it as faint trails."""
    last = flights[-1] if flights else None
    end = 0 if last is None else len(last.path) - 1
    now = end if now is None else min(now, end)
    threaded = threaded_by(last, now)

    picture = sky(level.name).copy()
    faint = Image.new("RGB", SIZE)
    pen = ImageDraw.Draw(faint)
    for body in level.bodies:
        if o := body.orbit:
            pen.ellipse(
                (o.x - o.radius, o.y - o.radius, o.x + o.radius, o.y + o.radius),
                outline=(40, 46, 84),
                width=2,
            )
    for old in flights[-5:-1]:
        draw_trail(pen, old.path, 0.22, 2)
    picture = ImageChops.add(picture, faint)

    light = Image.new("RGB", SIZE)
    pen = ImageDraw.Draw(light)
    draw_rings(pen, level, threaded)
    if last:
        draw_trail(pen, last.path[: now + 1], 1.0, 5)
    picture = light_up(picture, light, ((26, 1.5), (7, 0.9)))
    for body, (x, y) in zip(level.bodies, places_at(level.bodies, now), strict=True):
        ball = planet(body.look, round(body.radius))
        picture.paste(ball, (round(x) - ball.width // 2, round(y) - ball.height // 2), ball)

    light = Image.new("RGB", SIZE)
    pen = ImageDraw.Draw(light)
    if last is None:
        draw_aim(pen, level, *aim)
    draw_comet(pen, *(last.path[now] if last else level.start))
    if last:
        x, y = level.start
        pen.ellipse((x - 7, y - 7, x + 7, y + 7), outline=QUIET, width=2)
    return light_up(picture, light, ((30, 2.6), (8, 1.2)))


def render(state: JsonObject, step: int | None = None) -> Image.Image:
    """The game after the last launch, or `step` steps into it. Earlier launches stay as faint trails."""
    index = int(state["level"]) - 1
    level = LEVELS[index]
    here = [launch for launch in state["launches"] if launch["level"] == state["level"]]
    flights = [flight(index, a["angle"], a["power"]) for a in here]
    picture = scene(level, flights, step, (state["angle"], state["power"]))
    last = flights[-1] if flights else None
    end = len(last.path) if last else 0
    draw_words(picture, state, level, len(threaded_by(last, end if step is None else step)))
    return picture


def to_png(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def render_png(state: JsonObject) -> bytes:
    return to_png(render(state).resize(OUTPUT, Image.Resampling.LANCZOS))
