"""Play an island that somebody designed, in the browser, or film its plan next to the keeper's.

uv run python <this file> <island.json>                     plays it. Ctrl+C stops
uv run python <this file> <island.json> duel.local.webp     films both
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import measure_island  # noqa: F401  # Puts the game and this task on the path.
from grade import LUCK
from islands import Design, carry_out, read_design
from keeper import say
from measure import measure
from neapholm.engine import GREAT_NIGHT, NIGHTS, STAGES_PER_SHIP, Island, Job, flood
from neapholm.env import from_json, read_order, to_json
from neapholm.picture import draw_scene, night_sea
from neapholm.scene import DAY_SEA, paint
from neapholm.server import DEFAULT_PORT, GameServer
from PIL import Image, ImageDraw, ImageFont

from interfaces.serialization import JsonObject

CROP, HALF, BAR = (75, 40, 1125, 740), (420, 280), 34
DARK, FLEET, QUALITY = 0.82, 4, 60
DAY_MS, NIGHT_MS, FIRST_MS, LAST_MS = 170, 260, 1200, 3500
GAP, NAMES = 4, ("The designer's plan", "The keeper")
INK, PAPER = "#14202b", "#f4ead2"


class DesignedServer(GameServer):
    """The game's own page, but starting again gives this island and not one from a seed."""

    def __init__(self, design: Design, port: int) -> None:
        super().__init__(port)
        self.start = to_json(design.island)
        self.game.load_state(self.start)

    def restart(self, data: JsonObject) -> JsonObject:
        super().restart({})
        self.game.load_state(self.start)
        return self.view()


def shoot(island: Island, *, night: bool) -> Image.Image:
    if not night:
        return _small(paint(island, DAY_SEA, 0.0, 0))
    sea, tower = night_sea(island.nights[island.night].tide), island.tower()
    lit = tower is not None and island.timber > 0 and tower not in flood(island.tiles, sea)
    ships = island.stages // STAGES_PER_SHIP if lit else 0
    if island.beacon and island.night + 1 == GREAT_NIGHT:
        ships = FLEET
    return _small(paint(island, sea, DARK, ships))


def _small(scene: object) -> Image.Image:
    return draw_scene(scene).crop(CROP).resize(HALF, Image.Resampling.LANCZOS)


def scenes(design: Design) -> Iterator[tuple[Image.Image, int]]:
    """Each evening, each night, and the last morning, with the number of people."""
    island, steps = carry_out(design)
    before = to_json(design.island)
    yield shoot(design.island, night=False), design.island.hands
    for step in steps:
        if step.action.name == Job.SLEEP:
            evening = from_json(before)
            yield shoot(evening, night=False), evening.hands
            yield shoot(evening, night=True), evening.hands
        before = step.state
    for _ in range(2 * (NIGHTS - island.night) + 1):
        yield shoot(island, night=False), island.hands


def film(design: Design, output: Path) -> None:
    """Two games of one island, side by side."""
    theirs = tuple(read_order(say(order)) for order in measure(design, LUCK).keeper.orders)
    keepers = replace(design, plan=theirs)
    font = ImageFont.load_default(19)
    frames = []
    for i, both in enumerate(zip(scenes(design), scenes(keepers), strict=True)):
        frame = Image.new("RGB", (2 * HALF[0] + GAP, HALF[1] + BAR), INK)
        pen = ImageDraw.Draw(frame)
        for side, (name, (shown, people)) in enumerate(zip(NAMES, both, strict=True)):
            left = side * (HALF[0] + GAP)
            frame.paste(shown, (left, BAR))
            pen.text((left + 12, BAR // 2), f"{name}: {people} people", PAPER, font, anchor="lm")
        night = min(NIGHTS, (i + 1) // 2)
        pen.text((frame.width - 12, BAR // 2), f"night {night} of {NIGHTS}", PAPER, font, anchor="rm")
        frames.append(frame)
    times = [FIRST_MS, *([DAY_MS, NIGHT_MS] * NIGHTS), LAST_MS]
    frames[0].save(output, save_all=True, append_images=frames[1:], duration=times, loop=0, quality=QUALITY)
    print(f"wrote {output}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("island", type=Path)
    parser.add_argument("film", type=Path, nargs="?")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()
    try:
        design = read_design(args.island)
    except ValueError as error:
        sys.exit(f"cannot read this island: {error}")
    if args.film:
        film(design, args.film)
        return
    with DesignedServer(design, args.port) as server:
        print(f"This island is at http://127.0.0.1:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    main()
