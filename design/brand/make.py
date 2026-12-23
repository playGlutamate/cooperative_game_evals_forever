"""Draws the logo, the README banner and the social card. See README.md in this folder for how to run it."""

from __future__ import annotations

import argparse
import base64
import io
import math
import os
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageFilter

REPO = Path(__file__).resolve().parents[2]
MEDIA = REPO / "docs/media"
GAMES = REPO / "playtest_environments/pl/playglutamate"
SHEEP_ART = GAMES / "carrot_count_sheep_level_1/environment/assets"
TREE_ART = GAMES / "dendrology_battle/derived_tasks/extract_sprites/task/verifier/sprites"
WICKER_ART = GAMES / "wickerwood/environment/web/art.js"
FONT = REPO / "design/video/node_modules/@fontsource/wix-madefor-display/files"

# The same colours as design/video/src/lib/theme.js.
INK, PAPER, GRASS, HOT, GOLD = "#0b0d12", "#fbf8ef", "#3a7a3e", "#ff5a1f", "#ffd23f"
STOPS = ((0, GOLD), (0.45, HOT), (0.75, "#ff2e63"), (1, "#be6eff"))
TINTS = (None, (90, 140, 255), (255, 105, 180), (190, 110, 255))

LAP = 28.0  # Seconds for one runner to go once round.
SMALL = "@media (prefers-reduced-motion: reduce) { .moving { display: none } }"
STILL = "@media (prefers-reduced-motion: no-preference) { .still { display: none } }"


@dataclass(frozen=True, slots=True)
class Sprite:
    """One picture, or two poses side by side. `label` is drawn over it and never mirrored."""

    name: str
    image: Image.Image
    size: float
    poses: int = 1
    label: Image.Image | None = None
    faces_left: bool = False

    def label_shift(self, side: float) -> float:
        """How far to move the label when the body is mirrored, so it stays in the same place on it."""
        box = self.label.getbbox() if self.label else None
        return side * (1 - (box[0] + box[2]) / self.image.height) if box else 0


@dataclass(frozen=True, slots=True)
class Loop:
    """The endless track, centred on the origin."""

    rx: float
    ry: float
    width: float

    def point(self, turn: float) -> tuple[float, float]:
        a = turn * math.tau
        d = 1 + math.sin(a) ** 2
        return self.rx * math.cos(a) / d, self.ry * 2 * math.sin(a) * math.cos(a) / d

    def path(self, start: float = 0, end: float = 1) -> str:
        """Bezier curves through the exact curve, close enough that the eye and the arc length agree."""
        steps = max(4, round((end - start) * 48))
        h = (end - start) / steps
        parts = [f"M{_xy(self.point(start))}"]
        for i in range(steps):
            a, b = start + i * h, start + (i + 1) * h
            (ax, ay), (bx, by) = self.point(a), self.point(b)
            (au, av), (bu, bv) = self._slope(a), self._slope(b)
            first, second = (ax + au * h / 3, ay + av * h / 3), (bx - bu * h / 3, by - bv * h / 3)
            parts.append(f"C{_xy(first)} {_xy(second)} {_xy((bx, by))}")
        return "".join(parts) + ("Z" if end - start == 1 else "")

    def length(self, end: float = 1) -> float:
        points = [self.point(end * i / 4000) for i in range(4001)]
        return sum(math.dist(a, b) for a, b in pairwise(points))

    def _slope(self, turn: float) -> tuple[float, float]:
        e = 1e-5
        (ax, ay), (bx, by) = self.point(turn - e), self.point(turn + e)
        return (bx - ax) / (2 * e), (by - ay) / (2 * e)


def _xy(point: tuple[float, float]) -> str:
    return f"{point[0]:.1f} {point[1]:.1f}"


def runners() -> list[Sprite]:
    """Everyone on the track, in running order. A new game puts its own hero here."""
    sheep = Image.open(SHEEP_ART / "sheep_idle.png").convert("RGBA")
    digits = Image.open(SHEEP_ART / "sheep_digits.png").convert("RGBA")
    carrot = Image.open(SHEEP_ART / "carrot_idle.png").convert("RGBA")

    def flock(value: int) -> Sprite:
        cell = 2 * value - 1
        x, y = cell % 4 * 128, cell // 4 * 128
        return Sprite(f"sheep{value}", _poses(sheep, 128), 1.08, 2, digits.crop((x, y, x + 128, y + 128)))

    def player(index: int) -> Sprite:
        return Sprite(f"carrot{index + 1}", _poses(_tinted(carrot, TINTS[index]), 64), 0.95, 2)

    def tree(name: str, *, faces_left: bool = False) -> Sprite:
        art = Image.open(TREE_ART / f"{name}_front.png").convert("RGBA")
        return Sprite(name, art, 1.2, faces_left=faces_left)

    # Keep the number odd: with an even one, two runners always meet at the crossing.
    return [
        flock(3), Sprite("submarine", _submarine(), 1.2), tree("white_pine"), Sprite("comet", _comet(), 1.15),
        flock(2), Sprite("walker", _walker(), 1.4), player(0), tree("ginkgo", faces_left=True), flock(1),
        Sprite("lighthouse", _lighthouse(), 1.35), Sprite("keeper", _keeper(), 1.15),
    ]  # fmt: skip


def _submarine() -> Image.Image:
    """HUSH's submarine, with a porthole in the colour of each station."""
    hull, shade, light, dark = (255, 201, 61), (168, 98, 26), (255, 240, 176), (91, 52, 16)
    picture = Image.new("RGBA", (512, 512))
    pen = ImageDraw.Draw(picture)
    pen.rectangle((40, 262, 58, 398), fill=shade, outline=dark, width=6)
    pen.polygon([(130, 330), (62, 262), (62, 398)], fill=shade, outline=dark, width=8)
    pen.line([(300, 150), (300, 100), (336, 100)], fill=dark, width=14)
    pen.rounded_rectangle((218, 146, 330, 250), 18, fill=hull, outline=dark, width=8)
    pen.ellipse((92, 214, 476, 446), fill=shade, outline=dark, width=8)
    pen.ellipse((104, 220, 464, 400), fill=hull)
    pen.ellipse((160, 232, 400, 272), fill=light)
    for x, colour in zip((172, 244, 316, 388), ("#8ff4ff", "#b8f06a", "#ffae2b", "#ff8fc0"), strict=True):
        pen.ellipse((x - 27, 303, x + 27, 357), fill=colour, outline=dark, width=9)
    return picture.resize((128, 128), Image.Resampling.LANCZOS)


def _keeper() -> Image.Image:
    """Deeproot's keeper in pixels: a teal hood with two leaves, and a scarf in the wind."""
    colours = {
        "t": (56, 153, 153), "d": (38, 92, 102), "s": (255, 133, 51), "l": (140, 230, 92),
        "f": (250, 204, 166), "e": (46, 32, 54), "b": (107, 69, 61), "k": (20, 34, 40),
    }  # fmt: skip
    rows = (
        "................", "....ll....ll....", "....lll..lll....", "......lllll.....", ".......ll.......",
        "...kkkkkkkkkk...", "..kttttttttttk..", "..kttffffffffk..", "..kttffefffefk..", "..kttffefffefk..",
        "..kttffffffffk..", ".sskssssssssk...", "ss.ktttttttk....", "...kddddddddk...", "...kddk..kddk...",
        "...kbbk..kbbk...",
    )  # fmt: skip
    picture = Image.new("RGBA", (16, 16))
    for y, row in enumerate(rows):
        for x, cell in enumerate(row):
            if cell != ".":
                picture.putpixel((x, y), (*colours[cell], 255))
    return picture.resize((128, 128), Image.Resampling.NEAREST)


def _walker() -> Image.Image:
    """Wickerwood's walker, drawn by the game's own code."""
    draw = "document.body.innerHTML = `<svg width=256 height=256 viewBox='-6 -34 240 240'>"
    draw += "<defs>${patterns()}</defs>${BODIES.walker()}</svg>`"
    art = WICKER_ART.read_text(encoding="utf-8")
    page = f"<!doctype html><body style='margin:0'><script>{art};{draw}</script>"
    return _screenshot(page, 256, 256).resize((128, 128), Image.Resampling.LANCZOS)


def _comet() -> Image.Image:
    """Perihelion's comet: its white and blue head, with the trail behind it."""
    glow = Image.new("RGBA", (512, 512))
    pen = ImageDraw.Draw(glow)
    for i in range(60):
        x, radius = 40 + i * 5, 4 + i * 1.1
        pen.ellipse((x - radius, 330 - radius, x + radius, 330 + radius), fill=(90, 190, 230, 60 + 3 * i))
    pen.ellipse((230, 220, 450, 440), fill=(70, 110, 200, 170))
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    pen = ImageDraw.Draw(glow)
    for radius, colour in ((78, (70, 110, 200)), (60, (170, 215, 255)), (42, (255, 255, 255))):
        pen.ellipse((340 - radius, 330 - radius, 340 + radius, 330 + radius), fill=colour)
    return glow.resize((128, 128), Image.Resampling.LANCZOS)


def _lighthouse() -> Image.Image:
    """Neapholm's lighthouse with its lamp lit: white and red bands, a red cap, a stone foot."""
    white, red, stone, dark = (250, 246, 236), (208, 70, 58), (135, 135, 140), (30, 34, 44)
    picture = Image.new("RGBA", (512, 512))
    ImageDraw.Draw(picture).ellipse((156, 20, 356, 220), fill=(255, 222, 130, 120))
    picture = picture.filter(ImageFilter.GaussianBlur(22))
    pen = ImageDraw.Draw(picture)
    pen.ellipse((150, 400, 362, 476), fill=stone, outline=dark, width=8)
    half = [72 - 5 * i for i in range(6)]
    for i, (low, high) in enumerate(pairwise(half)):
        base, top = 440 - i * 52, 388 - i * 52
        band = [(256 - low, base), (256 - high, top), (256 + high, top), (256 + low, base)]
        colour = red if i % 2 else white
        pen.polygon(band, fill=colour)
        shaded = (*(int(c * 0.76) for c in colour), 255)
        pen.polygon([(256 + low // 4, base), (256 + high // 4, top), *band[2:]], fill=shaded)
    pen.line([(256 - 72, 440), (256 - 47, 180)], fill=dark, width=8)
    pen.line([(256 + 72, 440), (256 + 47, 180)], fill=dark, width=8)
    pen.rectangle((194, 168, 318, 186), fill=stone, outline=dark, width=6)
    pen.rectangle((220, 108, 292, 170), fill=(255, 222, 130), outline=dark, width=8)
    pen.polygon([(204, 110), (256, 54), (308, 110)], fill=red, outline=dark, width=8)
    return picture.resize((128, 128), Image.Resampling.LANCZOS)


def _poses(sheet: Image.Image, cell: int) -> Image.Image:
    return sheet.crop((0, 0, 2 * cell, cell))


def _tinted(image: Image.Image, tint: tuple[int, int, int] | None) -> Image.Image:
    if tint is None:
        return image
    grey = image.convert("L").point(lambda v: min(255, int(v * 1.4)))
    colour = Image.merge("RGB", [ImageChops.multiply(grey, Image.new("L", grey.size, c)) for c in tint])
    colour.putalpha(image.getchannel("A"))
    return colour


def _data_url(image: Image.Image) -> str:
    out = io.BytesIO()
    image.quantize(64, method=Image.Quantize.FASTOCTREE).save(out, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


def text(words: str, x: float, y: float, size: float, fill: str, weight: int = 600) -> str:
    """Type as outlines, so it looks the same everywhere and loads no font."""
    font = TTFont(FONT / f"wix-madefor-display-latin-{weight}-normal.woff2")
    glyphs, names, scale = font.getGlyphSet(), font.getBestCmap(), size / font["head"].unitsPerEm
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".removesuffix(".0"))
    for char in words:
        glyph = glyphs[names[ord(char)]]
        glyph.draw(TransformPen(pen, (scale, 0, 0, -scale, x, y)))
        x += glyph.width * scale - 0.015 * size
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def track(loop: Loop, *, moving: bool) -> str:
    """The painted loop. One strand is drawn again over the crossing, so it clearly passes over the other."""
    total = loop.length()
    period = total / round(total / (loop.width * 0.82))
    dash = (
        f'stroke-dasharray="{period * 0.49:.2f} {period * 0.51:.2f}" stroke-width="{loop.width * 0.07:.1f}"'
    )
    out = []
    for start, end in ((0.0, 1.0), (0.2, 0.3)):
        d = loop.path(start, end)
        # A touch longer than its outline, or the outline's cut ends show as hairlines.
        over = loop.path(start - 0.004, end + 0.004) if start else d
        offset = loop.length(start) if start else 0
        out.append(f'<path d="{d}" stroke="{INK}" stroke-width="{loop.width * 1.35:.1f}"/>')
        out.append(f'<path d="{over}" stroke="url(#paint)" stroke-width="{loop.width}"/>')
        flow = (
            f'<animate attributeName="stroke-dashoffset" from="{offset:.2f}" to="{offset - period:.2f}" '
            'dur="0.9s" repeatCount="indefinite"/>'
            if moving
            else ""
        )
        out.append(
            f'<path d="{d}" stroke="#fff8e6" stroke-opacity=".85" {dash} '
            f'stroke-dashoffset="{offset:.2f}">{flow}</path>'
        )
    return f'<g fill="none">{"".join(out)}</g>'


def paint(loop: Loop) -> str:
    stops = "".join(f'<stop offset="{at}" stop-color="{colour}"/>' for at, colour in STOPS)
    return (
        f'<linearGradient id="paint" gradientUnits="userSpaceOnUse" x1="{-loop.rx}" y1="{-loop.ry / 2}" '
        f'x2="{loop.rx}" y2="{loop.ry / 2}">{stops}</linearGradient>'
    )


def _art(sprite: Sprite) -> str:
    """The pictures of one runner, once, for every place that shows them."""
    body, label = sprite.image, sprite.label
    size = f'width="{body.width}" height="{body.height}"'
    out = f'<image id="{sprite.name}" class="pixels" {size} href="{_data_url(body)}"/>'
    if label:
        size = f'width="{label.width}" height="{label.height}"'
        out += f'<image id="{sprite.name}-label" class="pixels" {size} href="{_data_url(label)}"/>'
    return out


def _figure(sprite: Sprite, size: float, *, moving: bool) -> tuple[str, str]:
    """A sprite standing on the origin, as its body (which may be mirrored) and its label (which may not)."""
    side = size * sprite.size
    cell = sprite.image.height
    frame = f'<svg x="{-side / 2:.1f}" y="{-side * 0.86:.1f}" width="{side:.1f}" height="{side:.1f}" viewBox='
    pose = (
        '<animate attributeName="viewBox" calcMode="discrete" dur="0.4s" repeatCount="indefinite" '
        f'values="0 0 {cell} {cell};{cell} 0 {cell} {cell}"/>'
        if moving and sprite.poses > 1
        else ""
    )
    body = f'{frame}"0 0 {cell} {cell}">{pose}<use href="#{sprite.name}"/></svg>'
    label = f'{frame}"0 0 {cell} {cell}"><use href="#{sprite.name}-label"/></svg>' if sprite.label else ""
    return body, label


def crowd(loop: Loop, cast: Sequence[Sprite], size: float, *, moving: bool) -> str:
    """The runners, evenly spaced by arc length. Lap 0 is the right end, where they turn to run left."""
    total = loop.length()
    shade = (
        f'<ellipse cy="{-size * 0.02:.1f}" rx="{size * 0.32:.1f}" ry="{size * 0.09:.1f}" fill="#060a10" '
        'fill-opacity=".35"/>'
    )
    placed = []
    for i, sprite in enumerate(cast):
        lap = (i + 0.25) / len(cast)  # Leaves the crossing to one runner at a time.
        body, tag = _figure(sprite, size, moving=moving)
        shift = f"{sprite.label_shift(size * sprite.size):.1f}"
        left, right = (1, -1) if sprite.faces_left else (-1, 1)
        if moving:
            when = f'dur="{LAP}s" begin="{-lap * LAP:.2f}s" repeatCount="indefinite"'
            half = 'attributeName="transform" calcMode="discrete" keyTimes="0;.5"'
            swap = f"<animateTransform {half} {when} type="
            jump = (
                '<animateTransform attributeName="transform" type="translate" calcMode="spline" '
                f'dur="{0.42 + 0.03 * (i % 3):.2f}s" begin="{-i * 0.13:.2f}s" '
                f'repeatCount="indefinite" values="0 0;0 {-size * 0.12:.1f};0 0" keyTimes="0;.5;1" '
                'keySplines=".2 .6 .4 1;.6 0 .8 .4"/>'
            )
            body = f'<g>{swap}"scale" values="{left} 1;{right} 1"/>{body}</g>'
            tag = f'<g>{swap}"translate" values="{shift} 0;0 0"/>{tag}</g>' if tag else ""
            run = f'<animateMotion {when}><mpath href="#route"/></animateMotion>'
            placed.append((0.0, f"<g>{run}{shade}<g>{jump}{body}{tag}</g></g>"))
        else:
            x, y = loop.point(_turn_at(loop, lap * total))
            going_left = lap < 0.5
            body = f'<g transform="scale({left if going_left else right} 1)">{body}</g>'
            tag = f'<g transform="translate({shift if going_left else 0} 0)">{tag}</g>' if tag else ""
            placed.append((y, f'<g transform="translate({_xy((x, y))})">{shade}{body}{tag}</g>'))
    return "".join(part for _, part in sorted(placed, key=lambda item: item[0]))


def _turn_at(loop: Loop, distance: float) -> float:
    low, high = 0.0, 1.0
    for _ in range(24):
        middle = (low + high) / 2
        low, high = (middle, high) if loop.length(middle) < distance else (low, middle)
    return low


def field(width: int, height: int, cell: int) -> str:
    """The game's checkered field at night."""
    return (
        f'<pattern id="field" width="{2 * cell}" height="{2 * cell}" patternUnits="userSpaceOnUse">'
        f'<path fill="{GRASS}" fill-opacity=".13" '
        f'd="M0 0h{cell}v{cell}H0zM{cell} {cell}h{cell}v{cell}H{cell}z"/>'
        f'</pattern></defs><rect width="{width}" height="{height}" fill="{INK}"/>'
        f'<rect width="{width}" height="{height}" fill="url(#field)"/>'
    )


def logo() -> str:
    """The mark alone, on nothing. It holds up at 32 pixels and on any background."""
    loop = Loop(200, 104, 58)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-256 -128 512 256" role="img" '
        f'aria-label="Cooperative Game Evals Forever"><defs>{paint(loop)}</defs>'
        f"{track(loop, moving=False)}</svg>\n"
    )


def scene(
    width: int, height: int, loop: Loop, at: tuple[int, int], size: float, words: str, *, live: bool
) -> str:
    cast = runners()
    layers = [("still", False), ("moving", True)] if live else [("", False)]
    drawn = "".join(
        f'<g class="{name}">{track(loop, moving=moving)}{crowd(loop, cast, size, moving=moving)}</g>'
        for name, moving in layers
    )
    style = ".pixels { image-rendering: pixelated }" + (f" {SMALL} {STILL}" if live else "")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="Cooperative Game Evals Forever: agents playtest your games"><style>{style}</style>'
        f'<defs>{paint(loop)}<path id="route" d="{loop.path()}"/>{"".join(map(_art, cast))}'
        f"{field(width, height, 64)}"
        f'<g transform="translate({at[0]} {at[1]})">{drawn}</g>{words}</svg>\n'
    )


def banner() -> str:
    words = "".join(
        [
            text("Cooperative", 724, 128, 84, PAPER),
            text("Game Evals", 724, 214, 84, PAPER),
            text("Forever", 724, 300, 84, HOT),
            text("Agents playtest your games.", 727, 358, 32, GOLD),
        ]
    )
    return scene(1280, 416, Loop(278, 142, 46), (364, 214), 92, words, live=True)


def social_card() -> str:
    words = "".join(
        [
            text("Cooperative", 700, 208, 92, PAPER),
            text("Game Evals", 700, 304, 92, PAPER),
            text("Forever", 700, 400, 92, HOT),
            text("Agents playtest your games.", 703, 472, 38, GOLD),
        ]
    )
    return scene(1280, 640, Loop(272, 150, 48), (356, 326), 100, words, live=False)


def _screenshot(page: str, width: int, height: int) -> Image.Image:
    """What Chrome draws for a page, with nothing behind it."""
    with TemporaryDirectory() as folder:
        file, shot = Path(folder) / "page.html", Path(folder) / "page.png"
        file.write_text(page, encoding="utf-8")
        subprocess.run(
            [
                os.environ.get("CHROME", "google-chrome"), "--headless", "--no-sandbox", "--hide-scrollbars",
                "--default-background-color=00000000", f"--window-size={width},{height}",
                f"--screenshot={shot}", file.as_uri(),
            ],
            check=True,
            capture_output=True,
        )  # fmt: skip
        return Image.open(shot).convert("RGBA")


def photograph(svg: str, width: int, height: int, out: Path) -> None:
    """GitHub takes no SVG for the social card, so Chrome makes a PNG of it."""
    page = f"<!doctype html><style>body{{margin:0}}svg{{display:block}}</style>{svg}"
    _screenshot(page, width, height).convert("RGB").save(out, optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=MEDIA)
    out: Path = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    (out / "logo.svg").write_text(logo(), encoding="utf-8")
    (out / "banner.svg").write_text(banner(), encoding="utf-8")
    photograph(social_card(), 1280, 640, out / "social_card.png")


if __name__ == "__main__":
    main()
