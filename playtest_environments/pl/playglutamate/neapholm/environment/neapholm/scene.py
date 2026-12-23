"""The island as a list of flat shapes, back to front. Python and the browser both draw this one list."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .engine import HOUSE_BEDS, STAGES_PER_SHIP, Built, Ground, Hex, Island, Tile, flood, name_of

WIDTH, HEIGHT = 1200, 760
SIZE = 58.0
SQUASH = 0.6
RISE = 18.5
MIDDLE = (600.0, 420.0)
DAY_SEA = 0.55
BELOW_TIDE = 0.4

type Point = tuple[float, float]
type Colour = tuple[int, int, int]

CORNERS = [(math.sin(math.radians(60 * i)), -math.cos(math.radians(60 * i))) for i in range(6)]
# The corners at both ends of the edge shared with each neighbour, in the order of engine.DIRECTIONS.
EDGES = ((1, 2), (0, 1), (5, 0), (4, 5), (3, 4), (2, 3))

DEEP, SHOAL, FOAM = (24, 78, 104), (70, 178, 178), (232, 246, 240)
SAND, GRASS, MEADOW, SALTED = (214, 196, 148), (126, 172, 84), (158, 190, 98), (205, 208, 190)
EARTH, STONE, BRICK = (142, 104, 72), (150, 150, 154), (128, 122, 116)
LEAF, PINE, TRUNK = (62, 122, 78), (42, 98, 76), (98, 70, 50)
WHEAT, FURROW = (232, 194, 92), (188, 146, 66)
PLASTER, TILE_ROOF, THATCH = (244, 234, 214), (206, 92, 62), (190, 148, 84)
WHITE, RED, LAMP = (250, 246, 236), (208, 70, 58), (255, 222, 130)
NIGHT_TINT = (0.36, 0.46, 0.76)


@dataclass(slots=True)
class Scene:
    """`shapes` hold (kind, colour, alpha, points). `sea` shapes may sway. `glows` add light on top."""

    dusk: float
    shapes: list[tuple[str, Colour, float, list[Point]]] = field(default_factory=list)
    glows: list[tuple[Point, float, Colour, float]] = field(default_factory=list)
    tops: dict[str, Point] = field(default_factory=dict)

    def shape(
        self, colour: Colour, points: list[Point], alpha: float = 1.0, kind: str = "", lit: float = 0.0
    ) -> None:
        tint = [1 - self.dusk * (1 - lit) * (1 - share) for share in NIGHT_TINT]
        r, g, b = (min(255, max(0, round(c * t))) for c, t in zip(colour, tint, strict=True))
        self.shapes.append((kind, (r, g, b), alpha, points))

    def glow(self, at: Point, radius: float, colour: Colour, strength: float) -> None:
        if strength * self.dusk > 0.02:
            self.glows.append((at, radius, colour, strength * self.dusk))

    def to_json(self) -> dict[str, object]:
        return {
            "shapes": [
                [kind, "#" + bytes(colour).hex(), round(alpha, 3), [round(v, 1) for p in points for v in p]]
                for kind, colour, alpha, points in self.shapes
            ],
            "glows": [[round(x, 1), round(y, 1), r, list(c), round(s, 3)] for (x, y), r, c, s in self.glows],
            "tops": {name: [round(x, 1), round(y, 1)] for name, (x, y) in self.tops.items()},
        }


def spot(at: Hex, height: float) -> Point:
    q, r = at
    x = MIDDLE[0] + SIZE * math.sqrt(3) * (q + r / 2)
    return x, MIDDLE[1] + SIZE * 1.5 * SQUASH * r - RISE * height


def hexagon(at: Hex, height: float, scale: float = 1.0) -> list[Point]:
    x, y = spot(at, height)
    return [(x + SIZE * scale * cx, y + SIZE * scale * SQUASH * cy) for cx, cy in CORNERS]


def mix(a: Colour, b: Colour, share: float) -> Colour:
    r, g, bl = (round(x + (y - x) * share) for x, y in zip(a, b, strict=True))
    return r, g, bl


def shade(colour: Colour, by: float) -> Colour:
    r, g, b = (min(255, max(0, round(c * by))) for c in colour)
    return r, g, b


# Where the boat of a master waits.
MOORING = (5, -2)


def paint(island: Island, sea: float = DAY_SEA, dusk: float = 0.0, ships: int = 0, reach: int = 8) -> Scene:
    """`sea` is the height of the water, `reach` how far it goes, and `ships` how many are coming home."""
    scene = Scene(dusk)
    wet = flood(island.tiles, sea)
    around = [
        (q, r)
        for r in range(-reach - 2, reach + 3)
        for q in range(-2 * reach, 2 * reach + 1)
        if abs(q + r / 2) < reach
    ]
    fleet = {(-5, 1): 0, (4, 2): 1, (-2, -4): 2, (6, -4): 3}
    for at in sorted(around, key=lambda at: (at[1], at[0])):
        tile = island.tiles.get(at)
        luck = random.Random(at[0] * 1009 + at[1] * 9176 + 7)
        if tile is None:
            _open_sea(scene, at, sea, luck, wet, island)
            if (at in fleet and fleet[at] < ships) or (at == MOORING and island.offer):
                _ship(scene, spot(at, sea))
            continue
        scene.tops[name_of(at)] = spot(at, max(tile.height, sea) if at in wet else tile.height)
        _land(scene, tile, at, luck)
        if at in wet:
            _water(scene, at, sea, mix(SHOAL, DEEP, 0.12 * luck.random()), 0.72)
            _foam(scene, at, sea, wet, island)
        # What is built stays in sight until the water covers it.
        if at not in wet or sea - tile.height < 0.55 or tile.built is Built.TOWER:
            _things(scene, island, tile, at, luck)
    return scene


def _open_sea(scene: Scene, at: Hex, sea: float, luck: random.Random, wet: set[Hex], island: Island) -> None:
    q, r = at
    away = max(abs(q), abs(r), abs(q + r)) - 4
    colour = mix(SHOAL, DEEP, min(1.0, 0.32 + 0.17 * away) + 0.07 * (luck.random() - 0.5))
    _water(scene, at, sea, colour, 1.0)
    _foam(scene, at, sea, wet, island)


def _water(scene: Scene, at: Hex, sea: float, colour: Colour, alpha: float) -> None:
    # A little larger than the tile, so that no gap shows between two of them.
    scene.shape(colour, hexagon(at, sea, 1.012), alpha, "sea")


def _foam(scene: Scene, at: Hex, sea: float, wet: set[Hex], island: Island) -> None:
    outer, inner = hexagon(at, sea), hexagon(at, sea, 0.87)
    q, r = at
    steps = ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1))
    for (a, b), (dq, dr) in zip(EDGES, steps, strict=True):
        near = (q + dq, r + dr)
        if near in island.tiles and near not in wet:
            scene.shape(FOAM, [outer[a], outer[b], inner[b], inner[a]], 0.55, "sea")


def _land(scene: Scene, tile: Tile, at: Hex, luck: random.Random) -> None:
    dyke = tile.built is Built.DYKE
    top = {
        Ground.SHALLOWS: SAND,
        Ground.ROCK: STONE,
        Ground.WOOD: mix(GRASS, LEAF, 0.45),
        Ground.GRASS: mix(MEADOW, GRASS, min(1.0, tile.height / 4)),
    }[tile.ground]
    if dyke:
        top = mix(GRASS, SAND, 0.42)
    if tile.salt:
        top = mix(top, SALTED, 0.22 * tile.salt)
    top = shade(top, 0.96 + 0.08 * luck.random())
    side = BRICK if dyke else STONE if tile.ground is Ground.ROCK else EARTH
    upper = hexagon(at, tile.height)
    # One band for each step of height, so that height can be read off the cliff.
    for level in range(tile.height, 0, -1):
        high, low = hexagon(at, level), hexagon(at, level - 1)
        fade = (0.93, 1.05)[level % 2] if not dyke else (0.88, 1.08)[level % 2]
        for (a, b), light in (((4, 3), 0.98), ((3, 2), 0.72)):
            scene.shape(shade(side, light * fade), [high[a], high[b], low[b], low[a]])
    if tile.ground is not Ground.ROCK and tile.height:
        lip = hexagon(at, tile.height - 0.26)
        for (a, b), light in (((4, 3), 0.86), ((3, 2), 0.66)):
            scene.shape(shade(top, light), [upper[a], upper[b], lip[b], lip[a]])
    scene.shape(top, upper)
    scene.shape(shade(top, 1.07), hexagon(at, tile.height, 0.86), 0.7)
    if dyke:
        scene.shape(shade(SAND, 1.02), hexagon(at, tile.height, 0.5), 0.8)


def _things(scene: Scene, island: Island, tile: Tile, at: Hex, luck: random.Random) -> None:
    x, y = spot(at, tile.height)
    match tile.built:
        case Built.FIELD:
            _field(scene, at, tile.height)
        case Built.BIG_HOUSE:
            _house(scene, (x - 17, y), 1.05, shade(TILE_ROOF, 0.92), 2)
            _house(scene, (x + 16, y + 6), 1.05, TILE_ROOF, 2)
            if island.house_beds > HOUSE_BEDS:
                _house(scene, (x - 8, y + 16), 0.7, shade(TILE_ROOF, 1.1))
        case Built.HOUSE:
            _house(scene, (x - 13, y + 1), 1.0, TILE_ROOF)
            _house(scene, (x + 17, y + 9), 0.8, shade(TILE_ROOF, 0.88))
            if island.house_beds > HOUSE_BEDS:
                _house(scene, (x - 20, y + 15), 0.62, shade(TILE_ROOF, 1.1))
        case Built.HALL:
            _house(scene, (x, y + 3), 1.75, THATCH)
            _flag(scene, (x + 25, y - 30))
            for i in range(min(island.hands, 14)):
                _person(scene, (x - 36 + (i % 7) * 12, y + 17 + 7 * (i // 7) + (i % 2) * 2), i)
        case Built.TOWER:
            _tower(scene, (x, y + 4), island.stages)
        case _ if tile.ground is Ground.WOOD:
            places = [(-27, 0), (-9, -13), (12, -14), (29, -1), (-15, 10), (5, 3), (19, 13)]
            for dx, dy in sorted(places, key=lambda p: p[1]):
                height = 34 + luck.random() * 14
                _tree(scene, (x + dx + luck.random() * 5, y + dy), height, luck.choice((LEAF, PINE)))
        case _ if tile.ground is Ground.ROCK:
            for dx, dy, size in ((-17, -4, 15), (14, -6, 19), (1, 11, 12)):
                _boulder(scene, (x + dx, y + dy), size * (0.85 + 0.3 * luck.random()))
        case _ if tile.ground is Ground.GRASS and tile.built is Built.NOTHING and not tile.salt:
            for _ in range(5):
                tx, ty = x + luck.uniform(-32, 32), y + luck.uniform(-13, 14)
                scene.shape(shade(GRASS, 0.78), [(tx - 3, ty), (tx, ty - 7), (tx + 3, ty)], 0.75)


def _field(scene: Scene, at: Hex, height: int) -> None:
    scene.shape(FURROW, hexagon(at, height, 0.8))
    x, y = spot(at, height)
    for i in range(-3, 4):
        half = 0.8 * SIZE * SQUASH * (1 - abs(i) * 0.11) - 4
        cx, lean = x + i * 11, half * 0.42
        for part in range(4):
            top, low = -half + part * half / 2, -half + (part + 1) * half / 2 - 1
            a, b = cx - lean * top / half, cx - lean * low / half
            ears = [
                (a - 3.6, y + top),
                (a, y + top - 7),
                (a + 3.6, y + top),
                (b + 3.6, y + low),
                (b - 3.6, y + low),
            ]
            scene.shape(shade(WHEAT, 1.06 - 0.05 * (part % 2)), ears)


def _tree(scene: Scene, foot: Point, height: float, colour: Colour) -> None:
    x, y = foot
    scene.shape((20, 40, 30), _ellipse((x + 3, y + 1), 10, 4), 0.22)
    scene.shape(TRUNK, [(x - 2, y), (x + 2, y), (x + 2, y - 8), (x - 2, y - 8)])
    for i in range(3):
        base, tip, wide = y - 6 - i * height * 0.22, y - height * (0.56 + 0.22 * i), 12.5 - i * 2.9
        scene.shape(shade(colour, 1.16 + 0.07 * i), [(x - wide, base), (x, tip), (x, base + 3)])
        scene.shape(shade(colour, 0.82 + 0.05 * i), [(x + wide, base), (x, tip), (x, base + 3)])


def _boulder(scene: Scene, foot: Point, size: float) -> None:
    x, y = foot
    left, right, low = (x - size, y), (x + size, y - 1), (x + size * 0.1, y + size * 0.42)
    crown, back = (x - size * 0.25, y - size * 0.95), (x + size * 0.5, y - size * 0.72)
    scene.shape((30, 34, 44), _ellipse((x + 3, y + 3), size * 1.1, size * 0.4), 0.2)
    scene.shape(shade(STONE, 1.16), [left, crown, low])
    scene.shape(shade(STONE, 0.98), [crown, back, low])
    scene.shape(shade(STONE, 0.74), [back, right, low])


def _house(scene: Scene, foot: Point, scale: float, roof: Colour, floors: int = 1) -> None:
    """A gabled box seen from the south: the gable on the left, the long wall on the right."""
    x, y = foot
    w, d, h, p = 11 * scale, 17 * scale, (3 + 9 * floors) * scale, 12 * scale
    front, left = (x - 3 * scale, y + 7 * scale), (x - 3 * scale - w, y + scale)
    right = (front[0] + d, front[1] - 7 * scale)

    def up(point: Point, by: float) -> Point:
        return point[0], point[1] - by

    ridge_near = ((front[0] + left[0]) / 2, (front[1] + left[1]) / 2 - h - p)
    ridge_far = (ridge_near[0] + d, ridge_near[1] - 7 * scale)
    scene.shape((20, 30, 30), _ellipse((x + 4 * scale, y + 4 * scale), 19 * scale, 7 * scale), 0.22)
    scene.shape(PLASTER, [left, front, up(front, h), ridge_near, up(left, h)])
    scene.shape(shade(PLASTER, 0.8), [front, right, up(right, h), up(front, h)])
    over = 2.4 * scale
    eaves = [(front[0] - 1, front[1] - h + over), (right[0] + over, right[1] - h + over)]
    scene.shape(roof, [ridge_near, (ridge_far[0] + over, ridge_far[1]), eaves[1], eaves[0]])
    scene.shape(
        shade(roof, 0.72),
        [up(left, h - over), ridge_near, up(ridge_near, -3 * scale), up(left, h - 2 * over)],
    )
    door = ((front[0] + left[0]) / 2, (front[1] + left[1]) / 2)
    dw, dh = 2.3 * scale, 8 * scale
    scene.shape(
        shade(TRUNK, 0.9),
        [
            (door[0] - dw, door[1] - 1),
            (door[0] + dw, door[1] + 1.4),
            (door[0] + dw, door[1] - dh),
            (door[0] - dw, door[1] - dh - 1.4),
        ],
    )
    for floor in range(floors):
        for share in (0.3, 0.7):
            wx, wy = front[0] + d * share, front[1] - 7 * scale * share - (5 + 9 * floor) * scale
            size = 1.9 * scale
            window = [
                (wx - size, wy - size + 1),
                (wx + size, wy - size - 1),
                (wx + size, wy + size - 1),
                (wx - size, wy + size + 1),
            ]
            scene.shape(mix((104, 134, 148), LAMP, min(1.0, scene.dusk * 1.6)), window, lit=1.0)
            scene.glow((wx, wy), 26 * scale, (255, 176, 84), 0.42)


def _flag(scene: Scene, foot: Point) -> None:
    x, y = foot
    scene.shape(TRUNK, [(x - 1, y), (x + 1, y), (x + 1, y - 34), (x - 1, y - 34)])
    scene.shape(RED, [(x + 1, y - 34), (x + 21, y - 29), (x + 1, y - 22)], kind="flag")


COATS: tuple[Colour, ...] = ((196, 78, 66), (58, 98, 142), (222, 170, 70), (92, 128, 88), (126, 84, 130))


def _person(scene: Scene, foot: Point, number: int) -> None:
    x, y = foot
    coat = COATS[number % len(COATS)]
    scene.shape((20, 30, 30), _ellipse((x + 1, y), 4, 1.8), 0.25)
    scene.shape(coat, [(x - 3.4, y), (x + 3.4, y), (x + 1.8, y - 9), (x - 1.8, y - 9)])
    scene.shape((238, 200, 168), _ellipse((x, y - 11), 2.7, 2.9))


def _tower(scene: Scene, foot: Point, stages: int) -> None:
    x, y = foot
    step, wide = 11.5, 15.0
    scene.shape((20, 30, 30), _ellipse((x + 6, y + 3), 23, 9), 0.25)
    scene.shape(shade(STONE, 1.05), _ellipse((x, y), 20, 8.5))
    for i in range(stages):
        low, high = wide - i * 0.55, wide - (i + 1) * 0.55
        base, top = y - i * step, y - (i + 1) * step
        colour = WHITE if (i // STAGES_PER_SHIP) % 2 == 0 else RED
        arc = [(x + low * math.cos(a), base + low * 0.4 * math.sin(a)) for a in _angles(0, 180)]
        upper = [(x + high * math.cos(a), top + high * 0.4 * math.sin(a)) for a in _angles(180, 0)]
        scene.shape(shade(colour, 0.74), arc + upper, lit=0.15)
        bright = [p for p in arc if p[0] <= x + low * 0.25] + [p for p in upper if p[0] <= x + high * 0.25]
        scene.shape(colour, bright, lit=0.15)
    top, wide = y - stages * step, wide - stages * 0.55
    scene.shape(shade(STONE, 0.9), _ellipse((x, top), wide + 3, (wide + 3) * 0.42))
    if stages < STAGES_PER_SHIP:
        return
    lamp = mix((150, 176, 186), LAMP, min(1.0, scene.dusk * 1.6))
    scene.shape(lamp, [(x - 6, top), (x + 6, top), (x + 6, top - 13), (x - 6, top - 13)], lit=1.0)
    scene.shape(RED, [(x - 10, top - 12), (x + 10, top - 12), (x, top - 25)])
    light = (x, top - 7)
    scene.glow(light, 60, (255, 230, 150), 0.95)
    scene.glow(light, 260, (255, 196, 104), 0.40)


def _ship(scene: Scene, at: Point) -> None:
    x, y = at
    scene.shape(FOAM, _ellipse((x, y + 2), 27, 6), 0.35, "sea")
    scene.shape((92, 62, 48), [(x - 22, y - 7), (x + 24, y - 9), (x + 15, y + 3), (x - 15, y + 3)], lit=0.25)
    scene.shape(TRUNK, [(x - 1, y - 6), (x + 1, y - 6), (x + 1, y - 48), (x - 1, y - 48)], lit=0.25)
    scene.shape(WHITE, [(x + 3, y - 46), (x + 23, y - 15), (x + 3, y - 12)], lit=0.45)
    scene.shape(shade(WHITE, 0.86), [(x - 3, y - 42), (x - 17, y - 14), (x - 3, y - 12)], lit=0.45)
    scene.glow((x + 18, y - 12), 34, (255, 200, 120), 0.7)


def _angles(start: int, stop: int) -> list[float]:
    return [math.radians(start + (stop - start) * i / 10) for i in range(11)]


def _ellipse(at: Point, wide: float, high: float) -> list[Point]:
    return [
        (at[0] + wide * math.cos(math.tau * i / 14), at[1] + high * math.sin(math.tau * i / 14))
        for i in range(14)
    ]
