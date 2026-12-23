"""A tiny deterministic 3D renderer for level files. Needs only Pillow.

World axes: x runs east, y runs south, z runs up, and one tile is one unit. Every surface is a flat
parallelogram. Tiles are painted from far to near, which is exact for boxes on a grid.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property, lru_cache
from pathlib import Path

from carrot_count_sheep.engine import PEN, WALL, WATER, Board
from PIL import Image, ImageDraw, ImageOps

ASSETS = Path(__file__).resolve().parents[3] / "environment" / "assets"
SIZE = (960, 640)
SUPERSAMPLE = 3
NEAR = 0.05
CELL = 128
SPRITE_SCALE = 0.94 / CELL

GRASS = ((92, 160, 84), (84, 150, 77))
GRASS_SIDE = (120, 92, 62)
WATER_TOP = ((70, 130, 200), (64, 122, 190))
WATER_SIDE = (45, 88, 140)
GRID_LINE = (38, 60, 50)
WALL_TOP = (232, 246, 212)
BACKGROUND = (226, 220, 208)
SHADOW = (30, 50, 35, 90)
WATER_LEVEL = -0.12
SLAB_BOTTOM = -0.4
# Light on faces that look north, south, east and west.
SHADE = {(0, -1): 0.80, (0, 1): 1.0, (1, 0): 0.90, (-1, 0): 0.72}

type Vec = tuple[float, float, float]
type Colour = tuple[int, int, int]
type Surface = Colour | Image.Image


def _sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a: Vec, b: Vec, k: float = 1.0) -> Vec:
    return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)


def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a: Vec) -> Vec:
    length = math.sqrt(_dot(a, a))
    return (a[0] / length, a[1] / length, a[2] / length)


def _shade(colour: Colour, k: float) -> Colour:
    r, g, b = colour
    return (int(r * k), int(g * k), int(b * k))


@dataclass(frozen=True)
class Camera:
    """`fov` is the horizontal field of view in degrees."""

    eye: Vec
    target: Vec
    fov: float

    @cached_property
    def axes(self) -> tuple[Vec, Vec, Vec]:
        """Right, down and forward."""
        forward = _unit(_sub(self.target, self.eye))
        # x east, y south, z up is left-handed, so the usual cross products swap sides.
        right = _unit(_cross((0.0, 0.0, 1.0), forward))
        return right, _cross(right, forward), forward

    @property
    def heading(self) -> float:
        """Compass bearing in degrees: 0 looks north, 90 looks east."""
        _, _, forward = self.axes
        return math.degrees(math.atan2(forward[0], -forward[1])) % 360


@dataclass(frozen=True)
class Quad:
    """The points `origin + a*u + b*v` for a and b in 0..1. A texture's x follows u and its y follows v."""

    origin: Vec
    u: Vec
    v: Vec
    surface: Surface
    tag: int
    lines: bool = False


@dataclass(frozen=True)
class Solid:
    """A sprite given thickness. Its faces look south and north.

    `box` is the opaque part of the 128-pixel cell. `outline` holds the edge steps around the sprite:
    x0, y0, x1, y1, outward x, outward y and colour.
    """

    south: Image.Image
    north: Image.Image
    box: tuple[int, int, int, int]
    outline: tuple[tuple[int, int, int, int, int, int, Colour], ...]
    depth: float
    digit: tuple[Image.Image, Image.Image] | None = None


def _load(name: str, box: tuple[int, int, int, int]) -> Image.Image:
    with Image.open(ASSETS / name) as sheet:
        return sheet.convert("RGBA").crop(box).resize((CELL, CELL), Image.Resampling.NEAREST)


def _outline(
    sprite: Image.Image, step: int, top: int
) -> Iterator[tuple[int, int, int, int, int, int, Colour]]:
    """Walk the silhouette. Colours come from just inside the ink line, so wool stays white.

    Nothing above `top` gets sides: antennae are too thin to be slabs, and the faces still show them.
    """

    def pixel(x: int, y: int) -> tuple[int, int, int, int]:
        inside = 0 <= x < CELL and 0 <= y < CELL
        return sprite.getpixel((x, y)) if inside else (0, 0, 0, 0)  # type: ignore[return-value]

    half = step // 2
    for y in range(top, CELL, step):
        for x in range(0, CELL, step):
            cx, cy = x + half, y + half
            if pixel(cx, cy)[3] < 128:
                continue
            for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if pixel(cx + nx * step, cy + ny * step)[3] >= 128:
                    continue
                inward = [pixel(cx - nx * n, cy - ny * n) for n in range(0, 24, 2)]
                r, g, b, _ = max((p for p in inward if p[3] >= 128), key=lambda p: p[0] + p[1] + p[2])
                x0 = x + step if nx == 1 else x
                y0 = y + step if ny == 1 else y
                x1, y1 = (x0, y0 + step) if nx else (x0 + step, y0)
                yield x0, y0, x1, y1, nx, ny, (r, g, b)


def _opaque_box(image: Image.Image) -> tuple[int, int, int, int]:
    box = image.getchannel("A").getbbox()
    if box is None:
        raise ValueError("the sprite is empty")
    return box


def _solid(sprite: Image.Image, depth: float, top: int, digit: Image.Image | None = None) -> Solid:
    south, north = sprite, ImageOps.mirror(sprite)
    digits = None
    if digit is not None:
        box = _opaque_box(digit)
        # The number keeps its place on the body but is never mirrored.
        behind = Image.new("RGBA", digit.size)
        behind.paste(digit.crop(box), (CELL - box[2], box[1]))
        digits = (digit, behind)
        south = Image.alpha_composite(south, digit)
        north = Image.alpha_composite(north, behind)
    return Solid(south, north, _opaque_box(sprite), tuple(_outline(sprite, 4, top)), depth, digits)


@lru_cache
def sheep(value: int) -> Solid:
    cell = 2 * value - 1
    x, y = (cell % 4) * CELL, (cell // 4) * CELL
    digit = _load("sheep_digits.png", (x, y, x + CELL, y + CELL))
    return _solid(_load("sheep_idle.png", (0, 0, CELL, CELL)), 0.42, 0, digit)


@lru_cache
def carrot() -> Solid:
    return _solid(_load("carrot_idle.png", (0, 0, 64, 64)), 0.34, 36)


# Tags say what a painted pixel belongs to: a tile, something standing on it, a readable number or the sign.
BODY, DIGIT, SIGN = 0x100, 0x200, 0x300


def tile_tag(x: int, y: int) -> int:
    return 1 + y * 16 + x


class Painter:
    def __init__(self, camera: Camera, scale: int, *, tags: bool) -> None:
        self.camera = camera
        self.tags = tags
        self.size = (SIZE[0] * scale, SIZE[1] * scale)
        self.focal = self.size[0] / 2 / math.tan(math.radians(camera.fov) / 2)
        self.scale = scale
        self.image = Image.new("RGB", self.size, (0, 0, 0) if tags else BACKGROUND)
        self.pen = ImageDraw.Draw(self.image)

    def project(self, points: list[Vec]) -> list[tuple[float, float]]:
        """Clip to the near plane, then project."""
        right, down, forward = self.camera.axes
        seen = [_sub(p, self.camera.eye) for p in points]
        local = [(_dot(p, right), _dot(p, down), _dot(p, forward)) for p in seen]
        clipped: list[Vec] = []
        for a, b in zip(local, local[1:] + local[:1], strict=True):
            if a[2] >= NEAR:
                clipped.append(a)
            if (a[2] >= NEAR) != (b[2] >= NEAR):
                clipped.append(_add(a, _sub(b, a), (NEAR - a[2]) / (b[2] - a[2])))
        cx, cy = self.size[0] / 2, self.size[1] / 2
        return [(cx + self.focal * x / z, cy + self.focal * y / z) for x, y, z in clipped]

    def quad(self, quad: Quad) -> None:
        o, u, v = quad.origin, quad.u, quad.v
        shape = self.project([o, _add(o, u), _add(_add(o, u), v), _add(o, v)])
        if len(shape) < 3:
            return
        if isinstance(quad.surface, Image.Image):
            self._texture(quad, shape, quad.surface)
        else:
            self.pen.polygon(shape, fill=self._tag_colour(quad) if self.tags else quad.surface)
        if quad.lines and not self.tags:
            self.pen.line([*shape, shape[0]], fill=GRID_LINE, width=self.scale, joint="curve")

    @staticmethod
    def _tag_colour(quad: Quad) -> Colour:
        return (quad.tag >> 8, quad.tag & 255, 0)

    def _texture(self, quad: Quad, shape: list[tuple[float, float]], texture: Image.Image) -> None:
        left = max(0, math.floor(min(x for x, _ in shape)))
        top = max(0, math.floor(min(y for _, y in shape)))
        right = min(self.size[0], math.ceil(max(x for x, _ in shape)))
        bottom = min(self.size[1], math.ceil(max(y for _, y in shape)))
        if right <= left or bottom <= top:
            return
        warped = texture.transform(
            (right - left, bottom - top),
            Image.Transform.PERSPECTIVE,
            self._coefficients(quad, texture.size, left, top),
            Image.Resampling.NEAREST if self.tags else Image.Resampling.BILINEAR,
        )
        mask = Image.new("L", warped.size, 0)
        ImageDraw.Draw(mask).polygon([(x - left, y - top) for x, y in shape], fill=255)
        alpha = Image.composite(warped.getchannel("A"), Image.new("L", warped.size, 0), mask)
        if self.tags:
            solid = alpha.point(lambda a: 255 if a > 127 else 0)
            self.image.paste(self._tag_colour(quad), (left, top, right, bottom), solid)
        else:
            self.image.paste(warped.convert("RGB"), (left, top), alpha)

    def _coefficients(self, quad: Quad, size: tuple[int, int], left: int, top: int) -> tuple[float, ...]:
        """The map from image pixels to texture pixels, found by meeting each view ray with the plane."""
        right, down, forward = self.camera.axes
        cx, cy = self.size[0] / 2 - left, self.size[1] / 2 - top
        across = _add((0.0, 0.0, 0.0), right, 1 / self.focal)
        along = _add((0.0, 0.0, 0.0), down, 1 / self.focal)
        start = _add(_add(forward, right, -cx / self.focal), down, -cy / self.focal)
        to_plane = _sub(quad.origin, self.camera.eye)
        # Solve ray = a*u + b*v + c*to_plane, so the texture point is (a/c, b/c).
        rows = (_cross(quad.v, to_plane), _cross(to_plane, quad.u), _cross(quad.u, quad.v))
        a, b, c = ([_dot(row, part) for part in (across, along, start)] for row in rows)
        k = c[2]
        width, height = size
        return (*(n * width / k for n in a), *(n * height / k for n in b), c[0] / k, c[1] / k)


def paint(board: Board, painter: Painter) -> None:
    eye = painter.camera.eye
    cells = [(x, y) for y in range(board.height) for x in range(board.width)]
    cells.sort(key=lambda c: (-abs(c[0] + 0.5 - eye[0]) - abs(c[1] + 0.5 - eye[1]), c))
    for x, y in cells:
        _cell(board, painter, x, y)


def _cell(board: Board, painter: Painter, x: int, y: int) -> None:
    terrain = board.terrain((x, y))
    tag = tile_tag(x, y)
    wall, water = terrain == WALL, terrain == WATER
    top = WATER_LEVEL if water else 0.0
    for normal, k in SHADE.items():
        _side(painter, (x, y), normal, (top, SLAB_BOTTOM), _shade(WATER_SIDE if water else GRASS_SIDE, k))
        if wall:
            _side(painter, (x, y), normal, (1.0, 0.0), _brick()[normal])
    if wall:
        if painter.camera.eye[2] > 1:
            painter.quad(Quad((x, y, 1), (1, 0, 0), (0, 1, 0), WALL_TOP, tag, lines=True))
        return
    colour = (WATER_TOP if water else GRASS)[(x + y) % 2]
    painter.quad(Quad((x, y, top), (1, 0, 0), (0, 1, 0), colour, tag, lines=True))
    if terrain == PEN:
        sign = _load("put_here.png", (0, 0, CELL, CELL))
        painter.quad(Quad((x, y, 0), (1, 0, 0), (0, 1, 0), sign, SIGN | tag))
    if (x, y) in board.sheep:
        _stand(painter, x, y, sheep(board.sheep[(x, y)]))
    if (x, y) in board.players:
        _stand(painter, x, y, carrot())


def _side(
    painter: Painter,
    cell: tuple[int, int],
    normal: tuple[int, int],
    span: tuple[float, float],
    surface: Surface,
) -> None:
    """One side of a box, painted only when the camera is on that side of it. `span` is its top and bottom."""
    (x, y), (nx, ny), (top, bottom) = cell, normal, span
    eye = painter.camera.eye
    if (eye[0] - (x + max(nx, 0))) * nx + (eye[1] - (y + max(ny, 0))) * ny <= 0:
        return
    origin: Vec = (x + (normal in ((1, 0), (0, -1))), y + (normal in ((1, 0), (0, 1))), top)
    u: Vec = (ny, -nx, 0)
    v: Vec = (0, 0, bottom - top)
    if isinstance(surface, Image.Image):
        # A flat coat first, so the soft texture edge never shows the background.
        painter.quad(Quad(origin, u, v, GRID_LINE, tile_tag(x, y)))
    painter.quad(Quad(origin, u, v, surface, tile_tag(x, y)))


def _stand(painter: Painter, x: int, y: int, solid: Solid) -> None:
    tag = tile_tag(x, y)
    eye = painter.camera.eye
    left, _, right, foot = solid.box
    middle = (left + right) / 2
    near, far = y + 0.5 + solid.depth / 2, y + 0.5 - solid.depth / 2

    def at(px: float, py: float, depth: float) -> Vec:
        return (x + 0.5 + (px - middle) * SPRITE_SCALE, depth, (foot - py) * SPRITE_SCALE)

    if not painter.tags:
        painter.quad(Quad((x + 0.04, y + 0.16, 0), (0.92, 0, 0), (0, 0.68, 0), _shadow(), tag))
    sides: list[tuple[float, Quad]] = []
    for x0, y0, x1, y1, nx, ny, colour in solid.outline:
        a, b = at(x0, y0, far), at(x1, y1, far)
        if (eye[0] - a[0]) * nx + (a[2] - eye[2]) * ny <= 0:
            continue
        light = 1.0 if ny < 0 else 0.55 if ny > 0 else SHADE[(nx, 0)]
        side = Quad(a, _sub(b, a), (0, near - far, 0), _shade(colour, light), BODY | tag)
        sides.append((-abs(a[0] - eye[0]) - abs(a[2] - eye[2]), side))
    for _, side in sorted(sides, key=lambda s: s[0]):
        painter.quad(side)
    height = CELL * SPRITE_SCALE
    if eye[1] > near:
        origin, across, texture, which = at(0, 0, near), (height, 0.0, 0.0), solid.south, 0
    elif eye[1] < far:
        origin, across, texture, which = at(CELL, 0, far), (-height, 0.0, 0.0), solid.north, 1
    else:
        return
    painter.quad(Quad(origin, across, (0, 0, -height), texture, BODY | tag))
    if painter.tags and solid.digit:
        painter.quad(Quad(origin, across, (0, 0, -height), solid.digit[which], DIGIT | tag))


@lru_cache
def _brick() -> dict[tuple[int, int], Image.Image]:
    brick = _load("brick_wall.png", (0, 0, CELL, CELL))
    shaded = {n: brick.convert("RGB").point(lambda v, k=k: int(v * k)) for n, k in SHADE.items()}
    for image in shaded.values():
        image.putalpha(brick.getchannel("A"))
    return shaded


@lru_cache
def _shadow() -> Image.Image:
    image = Image.new("RGBA", (CELL, CELL), (*SHADOW[:3], 0))
    ImageDraw.Draw(image).ellipse((2, 2, CELL - 3, CELL - 3), fill=SHADOW)
    return image


def _compass(image: Image.Image, heading: float) -> None:
    """A dial seen from above: straight up is the way the camera looks, the red needle points north."""
    pen = ImageDraw.Draw(image)
    unit = image.width / SIZE[0]
    cx, cy, radius = 66 * unit, 66 * unit, 50 * unit
    rim = (cx - radius, cy - radius, cx + radius, cy + radius)
    pen.ellipse(rim, (250, 248, 240), (40, 40, 40), int(3 * unit))
    angle = math.radians(-heading)

    def polar(turn: float, length: float) -> tuple[float, float]:
        return cx + math.sin(angle + turn) * length * unit, cy - math.cos(angle + turn) * length * unit

    side = [polar(math.pi / 2, 8), polar(-math.pi / 2, 8)]
    pen.polygon([polar(0, 28), *side], fill=(200, 40, 40))
    pen.polygon([polar(math.pi, 28), *side], fill=(120, 120, 120))
    # The letter N, kept upright, just past the needle tip.
    nx, ny = polar(0, 38)
    w, h = 4 * unit, 6 * unit
    letter = [(nx - w, ny + h), (nx - w, ny - h), (nx + w, ny + h), (nx + w, ny - h)]
    pen.line(letter, fill=(200, 40, 40), width=int(2.5 * unit), joint="curve")


def render(board: Board, camera: Camera) -> Image.Image:
    painter = Painter(camera, SUPERSAMPLE, tags=False)
    paint(board, painter)
    _compass(painter.image, camera.heading)
    return painter.image.resize(SIZE, Image.Resampling.BOX)


def visible_pixels(board: Board, camera: Camera) -> dict[int, int]:
    """How many pixels of the finished image show each tag."""
    painter = Painter(camera, 1, tags=True)
    paint(board, painter)
    # The dial covers part of the picture.
    ImageDraw.Draw(painter.image).ellipse((16, 16, 116, 116), fill=(0, 0, 0))
    colours = painter.image.getcolors(SIZE[0] * SIZE[1]) or []
    return {(r << 8) | g: count for count, (r, g, _) in colours if (r, g) != (0, 0)}  # type: ignore[misc]
