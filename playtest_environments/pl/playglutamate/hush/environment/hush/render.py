"""A still picture of a state, for GIFs and for tools without a browser. Needs Pillow; never changes state.

`web/render.js` is the full picture. This one keeps its colours and leaves out what needs motion.
"""

from __future__ import annotations

import io
import math
from itertools import pairwise

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from interfaces.serialization import JsonObject

TILE = 48
SCALE = 2
WATER_TOP, WATER_DEEP = (22, 82, 100), (8, 30, 52)
ROCK, RIM = (6, 13, 20), (62, 128, 136)
RUBBLE, RUBBLE_RIM = (62, 45, 37), (150, 104, 72)
SUB, SUB_DARK = (255, 201, 61), (150, 88, 24)
BEAST, BEAST_RIM, GLOW = (42, 10, 36), (194, 42, 102), (255, 59, 107)
DIVER, EXIT, DECOY = (185, 255, 216), (165, 236, 255), (255, 174, 43)
SOUNDS = {"engine": (79, 227, 210), "ping": (143, 244, 255), "winch": (255, 123, 74), "decoy": DECOY}
STATIONS = {"sonar": (143, 244, 255), "chart": (184, 240, 106), "engine": DECOY, "helm": (255, 143, 192)}
BANNERS = {"won": "ESCAPED", "sunk": "SUNK", "no_air": "OUT OF AIR"}

type Point = tuple[float, float]
type Colour = tuple[int, int, int]


def _centre(cell: list[int]) -> Point:
    return ((cell[0] + 0.5) * TILE * SCALE, (cell[1] + 0.5) * TILE * SCALE)


def _circle(draw: ImageDraw.ImageDraw, at: Point, radius: float, colour: Colour) -> None:
    draw.ellipse((at[0] - radius, at[1] - radius, at[0] + radius, at[1] + radius), fill=colour)


def _rock(canvas: Image.Image, cells: list[tuple[int, int]], body: Colour, rim: Colour) -> None:
    """Cells melted together: blurred, then cut at a threshold."""
    unit = TILE * SCALE
    mask = Image.new("L", canvas.size)
    draw = ImageDraw.Draw(mask)
    for x, y in cells:
        # Rock at the border goes on past it, or the blur would open the edge of the cave.
        left, top = (-unit if x == 0 else x * unit), (-unit if y == 0 else y * unit)
        draw.rectangle((left, top, (x + 1) * unit, (y + 1) * unit), fill=255)
    soft = mask.filter(ImageFilter.GaussianBlur(unit * 0.2))
    canvas.paste(rim, mask=soft.point(lambda v: 255 if v > 118 else 0))
    canvas.paste(body, mask=soft.point(lambda v: 255 if v > 150 else 0))


def _body(state: JsonObject) -> list[Point]:
    """Points from tail to head along the cells it swam through."""
    points = [_centre(c) for c in state["trail"]]
    line: list[Point] = []
    for (ax, ay), (bx, by) in pairwise(points):
        line += [(ax + (bx - ax) * i / 12, ay + (by - ay) * i / 12) for i in range(12)]
    line.append(points[-1])
    half = 9
    return [
        (sum(p[0] for p in near) / len(near), sum(p[1] for p in near) / len(near))
        for i in range(len(line))
        if (near := line[max(0, i - half) : i + half + 1])
    ]


def _beast(draw: ImageDraw.ImageDraw, state: JsonObject) -> None:
    unit = TILE * SCALE
    if state["mood"] == "asleep" or len(state["trail"]) < 2:
        x, y = _centre(state["beast"])
        for i in range(90, -1, -1):
            turn, reach = i * 0.115, (0.09 + i * 0.0052) * unit
            at = (x + math.cos(turn) * reach, y + math.sin(turn) * reach * 0.9)
            _circle(draw, at, 0.13 * unit, BEAST_RIM if i % 9 == 0 else BEAST)
        return
    line = _body(state)
    count = len(line)
    for grow, colour in ((0.035, BEAST_RIM), (0.0, BEAST)):
        for i, at in enumerate(line):
            _circle(draw, at, (0.06 + 0.26 * (i / count) ** 0.7 + grow) * unit, colour)
    for i in range(4, count - 8, 9):
        _circle(draw, line[i], 0.05 * unit, GLOW)
    (hx, hy), (nx, ny) = line[-1], line[max(0, count - 14)]
    angle = math.atan2(hy - ny, hx - nx)
    _circle(draw, (hx, hy), 0.42 * unit, BEAST_RIM)
    _circle(draw, (hx, hy), 0.38 * unit, BEAST)

    def spot(turn: float, reach: float) -> Point:
        return (hx + math.cos(angle + turn) * reach * unit, hy + math.sin(angle + turn) * reach * unit)

    draw.polygon([spot(math.pi, 0.1), spot(-0.6, 0.46), spot(0.6, 0.46)], fill=GLOW)
    for side in (-1, 1):
        for reach in (0.2, 0.29, 0.38):
            tooth = [
                spot(side * 0.75, reach),
                spot(side * 0.75, reach + 0.08),
                spot(side * 0.3, reach + 0.03),
            ]
            draw.polygon(tooth, fill=(255, 233, 226))


def _submarine(draw: ImageDraw.ImageDraw, state: JsonObject) -> None:
    unit = TILE * SCALE
    x, y = _centre(state["sub"])
    draw.rectangle((x - 0.12 * unit, y - 0.42 * unit, x + 0.13 * unit, y - 0.1 * unit), fill=SUB)
    draw.ellipse((x - 0.5 * unit, y - 0.27 * unit, x + 0.5 * unit, y + 0.27 * unit), fill=SUB_DARK)
    draw.ellipse((x - 0.5 * unit, y - 0.28 * unit, x + 0.5 * unit, y + 0.2 * unit), fill=SUB)
    for i, (name, colour) in enumerate(STATIONS.items()):
        busy = state["station"] == name and state["status"] == "playing"
        at = (x + (-0.27 + i * 0.18) * unit, y - 0.02 * unit)
        _circle(draw, at, 0.085 * unit, (70, 40, 12))
        _circle(draw, at, 0.06 * unit, (255, 255, 255) if busy else colour)
    if state["hull"] < 2:
        zigzag = [(-0.35, -0.15), (-0.2, 0.04), (-0.1, -0.12), (0.02, 0.1), (0.14, -0.05), (0.2, 0.18)]
        draw.line([(x + a * unit, y + b * unit) for a, b in zigzag], fill=(26, 4, 8), width=5)


def _lights(size: tuple[int, int], state: JsonObject) -> Image.Image:
    unit = TILE * SCALE
    lights = Image.new("RGB", size)
    draw = ImageDraw.Draw(lights)
    x, y = _centre(state["sub"])
    _circle(draw, (x, y), 1.5 * unit, (110, 98, 60))
    ex, ey = _centre(state["exit"])
    _circle(draw, (ex + unit, ey), 2.2 * unit, (90, 140, 160))
    for diver in state["divers"]:
        _circle(draw, _centre(diver), 0.75 * unit, (50, 100, 80))
    red = 1.0 if state["mood"] == "hunting" else 0.5
    _circle(draw, _centre(state["beast"]), 1.1 * unit, (int(150 * red), int(28 * red), int(56 * red)))
    return lights.filter(ImageFilter.GaussianBlur(unit * 0.6))


def _hud(canvas: Image.Image, state: JsonObject) -> None:
    unit = TILE * SCALE
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, canvas.width, unit * 0.96), fill=(2, 9, 15))
    font = ImageFont.load_default(int(unit * 0.42))
    x, middle = unit * 0.5, unit * 0.5
    bars: tuple[tuple[str, int, int, Colour], ...] = (
        ("AIR", state["air"], 22, EXIT),
        ("BATTERY", state["battery"], 20, STATIONS["chart"]),
        ("HULL", state["hull"], 2, SUB),
        ("DECOYS", state["decoys"], 3, DECOY),
        ("DIVERS", state["rescued"], len(state["all_divers"]), DIVER),
    )
    for label, value, full, colour in bars:
        draw.text((x, middle), label, font=font, fill=(127, 163, 171), anchor="lm")
        x += draw.textlength(label, font=font) + unit * 0.2
        step = unit * 2.4 / full
        for i in range(full):
            shade = colour if i < value else (28, 42, 50)
            draw.rectangle((x, middle - unit * 0.17, x + step * 0.72, middle + unit * 0.17), fill=shade)
            x += step
        x += unit * 0.45


def draw(state: JsonObject) -> Image.Image:
    grid, chart = state["grid"], state["chart"]
    unit = TILE * SCALE
    size = (len(grid[0]) * unit, len(grid) * unit)
    ramp = Image.linear_gradient("L").resize(size)
    canvas = Image.composite(Image.new("RGB", size, WATER_DEEP), Image.new("RGB", size, WATER_TOP), ramp)
    cells = [(x, y) for y, row in enumerate(grid) for x, c in enumerate(row) if c == "#"]
    _rock(canvas, cells, ROCK, RIM)
    _rock(canvas, [(x, y) for x, y in cells if chart[y][x] != "#"], RUBBLE, RUBBLE_RIM)
    pen = ImageDraw.Draw(canvas)
    waves = [(s["at"], s["loudness"], SOUNDS.get(s["source"], (255, 255, 255))) for s in state["sounds"]]
    if state["pinged"]:
        waves = [(state["sub"], 10, SOUNDS["ping"])]
    # Only a line drawn dimly: at full strength four diamonds would hide the cave.
    rings = Image.new("RGB", size)
    ring = ImageDraw.Draw(rings)
    for at, loudness, colour in waves:
        (x, y), reach = _centre(at), (loudness + 0.5) * unit
        corners = [(x, y - reach), (x + reach, y), (x, y + reach), (x - reach, y), (x, y - reach)]
        dim: Colour = (int(colour[0] * 0.55), int(colour[1] * 0.55), int(colour[2] * 0.55))
        ring.line(corners, fill=dim, width=5)
    for diver in state["divers"]:
        x, y = _centre(diver)
        pen.line((x, y - 0.1 * unit, x, y + 0.3 * unit), fill=(53, 112, 95), width=int(0.18 * unit))
        _circle(pen, (x, y - 0.17 * unit), 0.17 * unit, (230, 176, 76))
        _circle(pen, (x, y - 0.17 * unit), 0.1 * unit, DIVER)
    if state["decoy"]:
        _circle(pen, _centre(state["decoy"]), 0.2 * unit, DECOY)
    _beast(pen, state)
    _submarine(pen, state)
    canvas = ImageChops.add(ImageChops.add(canvas, _lights(size, state)), rings)
    _hud(canvas, state)
    if text := BANNERS.get(state["outcome"]):
        pen = ImageDraw.Draw(canvas)
        middle = (size[0] / 2, size[1] / 2)
        font = ImageFont.load_default(int(unit * 1.8))
        pen.text(
            middle, text, font=font, fill=(239, 253, 255), anchor="mm", stroke_width=12, stroke_fill=ROCK
        )
    return canvas.resize((size[0] // SCALE, size[1] // SCALE), Image.Resampling.LANCZOS)


def render_png(state: JsonObject) -> bytes:
    out = io.BytesIO()
    draw(state).save(out, "PNG")
    return out.getvalue()
