"""A still picture of the game with Pillow: small cubes seen from the south-east, cut open below ground.

`core replay` uses it. The film (`film.py`) is what the browser player shows.
"""

from __future__ import annotations

import io
from functools import lru_cache

from PIL import Image, ImageDraw

from deeproot.blocks import ID, LAYER, MILESTONES, PALETTE, ROW, SOLID, SX, SY, SZ
from deeproot.engine import Game

WIDTH, HEIGHT = 640, 480
HALF, QUARTER, TALL = 10, 5, 11  # half a cube's width, a quarter of it, and the height of its sides
AROUND = 15

type Colour = tuple[int, int, int]

COLOURS: dict[str, Colour] = {
    "bedstone": (44, 42, 52),
    "stone": (128, 130, 138),
    "dirt": (124, 88, 60),
    "grass": (104, 168, 78),
    "sand": (222, 204, 148),
    "water": (62, 124, 196),
    "log": (104, 74, 48),
    "leaves": (62, 128, 66),
    "pale_log": (214, 204, 184),
    "amber_leaves": (226, 156, 58),
    "plank": (186, 144, 92),
    "workbench": (156, 104, 58),
    "furnace": (92, 92, 100),
    "torch": (255, 206, 96),
    "coal_ore": (66, 66, 74),
    "iron_ore": (206, 158, 126),
    "deeprock": (58, 54, 74),
    "rootrock": (92, 76, 104),
    "moss": (72, 128, 112),
    "root": (150, 112, 82),
    "heartroot": (240, 96, 116),
    "glowcap": (110, 236, 214),
    "ember": (255, 122, 46),
    "berry_bush": (196, 60, 84),
    "bare_bush": (84, 128, 72),
    "tall_grass": (124, 188, 92),
    "flower_red": (232, 84, 84),
    "flower_blue": (104, 132, 240),
    "sapling": (148, 224, 120),
    "blossom": (250, 176, 206),
    "heartwood": (128, 84, 70),
    "snow": (238, 244, 250),
    "blight": (96, 82, 90),
    "gall": (190, 214, 70),
}
MOBS: dict[str, Colour] = {
    "puffling": (246, 236, 220),
    "husk": (106, 132, 98),
    "rootling": (176, 86, 142),
    "glowmoth": (252, 244, 170),
    "gnaw": (214, 62, 82),
    "gnaw_segment": (164, 72, 96),
}
PLAYER: Colour = (56, 142, 240)
SMALL = frozenset(ID[n] for n in ("torch", "glowcap", "tall_grass", "flower_red", "flower_blue", "sapling"))
GLOWING = frozenset(ID[n] for n in ("torch", "glowcap", "ember", "heartroot", "gall"))


def _shade(colour: Colour, by: float) -> Colour:
    r, g, b = colour
    return min(255, int(r * by)), min(255, int(g * by)), min(255, int(b * by))


def _light(game: Game) -> float:
    if not game.is_night:
        return 1.0
    into = min(abs(game.day - 0.75), abs(game.day - 0.25))
    return max(0.45, 1.0 - into * 8)


@lru_cache(maxsize=512)
def _cube(colour: Colour, size: int) -> Image.Image:
    """`size` is the width of half a cube. Smaller cubes stand for plants and creatures."""
    quarter, tall = size // 2, size * TALL // HALF
    image = Image.new("RGBA", (2 * size + 1, 2 * quarter + tall + 1))
    draw = ImageDraw.Draw(image)
    mid, right = size, 2 * size
    draw.polygon([(0, quarter), (mid, 2 * quarter), (mid, 2 * quarter + tall), (0, quarter + tall)],
                 fill=_shade(colour, 0.78))  # fmt: skip
    draw.polygon([(mid, 2 * quarter), (right, quarter), (right, quarter + tall), (mid, 2 * quarter + tall)],
                 fill=_shade(colour, 0.6))  # fmt: skip
    draw.polygon([(mid, 0), (right, quarter), (mid, 2 * quarter), (0, quarter)], fill=colour)
    return image


def _picture(game: Game) -> Image.Image:
    p = game.players[0]
    outside = game._sky(p.x, p.y + 1, p.z) or game.world.heights[p.x + ROW * p.z] <= p.y + 1
    light = _light(game) if outside else 0.9
    sky = _shade((150, 200, 236), light) if outside else (16, 13, 22)
    picture = Image.new("RGB", (WIDTH, HEIGHT), sky)
    top = SY - 1 if outside else p.y + 2
    low = max(0, p.y - (12 if outside else 6))
    blocks = game.blocks
    actors: dict[tuple[int, int, int], list[tuple[Colour, int, int]]] = {}
    for q in game.players:
        actors.setdefault((q.x, q.y, q.z), []).append((PLAYER, 7, 0))
        actors.setdefault((q.x, q.y + 1, q.z), []).append(((240, 204, 170), 6, 0))
    for m in game.mobs:
        size = {"glowmoth": 3, "gnaw": 10, "gnaw_segment": 9}.get(m.kind, 7)
        actors.setdefault((m.x, m.y, m.z), []).append((MOBS[m.kind], size, 0))
        if m.kind == "husk":
            actors.setdefault((m.x, m.y + 1, m.z), []).append((_shade(MOBS["husk"], 1.25), 6, 0))
    for y in range(low, top + 1):
        for z in range(max(0, p.z - AROUND), min(SZ, p.z + AROUND + 1)):
            for x in range(max(0, p.x - AROUND), min(SX, p.x + AROUND + 1)):
                i = x + ROW * z + LAYER * y
                block = blocks[i]
                here = actors.get((x, y, z), ())
                if not (block or here):
                    continue
                # Cut away whatever stands between the camera and the player.
                ahead = (x - p.x) + (z - p.z)
                if block and y > p.y and 0 < ahead < 9 and abs((x - p.x) - (z - p.z)) < 5:
                    block = 0
                if block and not here and y < top and x + 1 < SX and z + 1 < SZ:
                    covered = blocks[i + LAYER], blocks[i + 1], blocks[i + ROW]
                    if all(SOLID[c] for c in covered) and x < p.x + AROUND and z < p.z + AROUND:
                        continue
                left = WIDTH // 2 + ((x - p.x) - (z - p.z)) * HALF
                up = HEIGHT // 2 + 30 + ((x - p.x) + (z - p.z)) * QUARTER - (y - p.y) * TALL
                if not (-HALF * 2 < left < WIDTH + HALF * 2 and -30 < up < HEIGHT + 30):
                    continue
                shapes = [(COLOURS[PALETTE[block]], 5 if block in SMALL else HALF, block)] if block else []
                for colour, size, kind in [*shapes, *here]:
                    lit = 1.0 if kind in GLOWING else light * (0.86 + 0.02 * ((x * 7 + y * 3 + z * 5) % 8))
                    cube = _cube(_shade(colour, round(lit, 2)), size)
                    drop = (HALF - size) // 2 + (TALL - size * TALL // HALF) + (HALF - size) // 2
                    picture.paste(cube, (left - size, up - QUARTER + drop), cube)
    return picture


def _panel(game: Game, picture: Image.Image) -> None:
    p = game.players[0]
    draw = ImageDraw.Draw(picture, "RGBA")
    draw.rectangle((0, 0, WIDTH, 40), fill=(14, 12, 20, 190))
    for row, (value, colour) in enumerate(((p.health, (232, 72, 84)), (p.food, (238, 176, 72)))):
        draw.rectangle((10, 8 + row * 13, 130, 17 + row * 13), fill=(50, 46, 60, 255))
        draw.rectangle((10, 8 + row * 13, 10 + 6 * value, 17 + row * 13), fill=(*colour, 255))
    clock = int(game.day * 24)
    draw.text((142, 6), f"step {game.step_count}   {clock:02}:{int(game.day * 1440) % 60:02}", fill="white")
    draw.text((142, 21), f"{len(game.milestones)}/{len(MILESTONES)}  {' '.join(game.milestones)}",
              fill=(180, 240, 170))  # fmt: skip
    draw.rectangle((0, HEIGHT - 20, WIDTH, HEIGHT), fill=(14, 12, 20, 190))
    carried = "  ".join(f"{name} {count}" for name, count in p.inventory.items())
    draw.text((10, HEIGHT - 16), (carried or "nothing carried")[:105], fill="white")


def render_png(game: Game) -> bytes:
    picture = _picture(game)
    _panel(game, picture)
    out = io.BytesIO()
    picture.quantize(128, dither=Image.Dither.NONE).save(out, "PNG", optimize=True)
    return out.getvalue()
