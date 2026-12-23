"""Makes the looping picture of a game from a list of orders, one day and one night at a time.

uv run python .../baselines/film.py docs/media/neapholm.webp
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from keeper import Island, Job, learn, make_island, order, search
from neapholm.engine import NAMES, STAGES_PER_SHIP, Craft
from neapholm.picture import draw_scene, night_sea
from neapholm.scene import DAY_SEA, paint
from PIL import Image

SOLUTION = Path(__file__).resolve().parent.parent / "derived_tasks/hold_the_island/task/solution/actions.json"
SEED = 6
GAME = Path(__file__).resolve().parent.parent
STILL_SIZE = (960, 600)
STILL_CROP = (30, 20, 1170, 732)
MANY = range(1000, 1004)
# On which night each still is taken, where it goes, and how dark it is.
STILLS = {
    17: (GAME / "poster.jpg", 0.7),
    12: (GAME / "derived_tasks/hold_the_island/picture.jpg", 0.0),
}
SIZE = (720, 480)
CROP = (75, 40, 1125, 740)
QUALITY = 72


def shoot(island: Island, sea: float = DAY_SEA, dusk: float = 0.0, ships: int = 0) -> Image.Image:
    return draw_scene(paint(island, sea, dusk, ships)).crop(CROP).resize(SIZE, Image.Resampling.LANCZOS)


def still(island: Island, tide: float, path: Path, dusk: float) -> None:
    """By day the sea is low. By night the tide is in and the ships are here."""
    ships = island.stages // STAGES_PER_SHIP if dusk else 0
    picture = draw_scene(paint(island, tide if dusk else DAY_SEA, dusk, ships))
    picture.crop(STILL_CROP).resize(STILL_SIZE, Image.Resampling.LANCZOS).save(path, quality=88)


def many(path: Path) -> None:
    """Four islands that nobody had planned for, on their last morning."""
    sheet = Image.new("RGB", STILL_SIZE)
    wide, high = STILL_SIZE[0] // 2, STILL_SIZE[1] // 2
    for i, seed in enumerate(MANY):
        last = draw_scene(paint(search(seed, 60).island)).crop(STILL_CROP)
        sheet.paste(last.resize((wide, high), Image.Resampling.LANCZOS), (i % 2 * wide, i // 2 * high))
    sheet.save(path, quality=88)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("output", type=Path)
    parser.add_argument("--stills", action="store_true", help="also draw the pictures of the gallery")
    args = parser.parse_args()
    if args.stills:
        many(GAME / "derived_tasks/plan_every_island/picture.jpg")
    calls = json.loads(SOLUTION.read_text(encoding="utf-8"))
    island = make_island(SEED)
    frames, times = [shoot(island)], [900]
    for text in (line for call in calls for line in call["arguments"]["orders"]):
        job, _, tile = text.partition(" ")
        if job == Job.SLEEP:
            tide = night_sea(island.nights[island.night].tide)
            frames.append(shoot(island))
            times.append(260)
            if args.stills and island.night in STILLS:
                still(island, tide, *STILLS[island.night])
            # The great tides get the time they deserve.
            if island.nights[island.night].tide == 4 or island.night == 8:
                for share in (0.2, 0.4, 0.6, 0.8, 1.0):
                    ships = island.stages // STAGES_PER_SHIP if share == 1 else 0
                    frames.append(shoot(island, DAY_SEA + (tide - DAY_SEA) * share, 0.82 * share, ships))
                    times.append(900 if share == 1 else 130)
        if job == Job.LEARN:
            learn(island, Craft(tile))
        else:
            order(island, Job(job), NAMES.get(tile))
    frames.append(shoot(island))
    times.append(2200)
    rest = frames[1:]
    frames[0].save(args.output, save_all=True, append_images=rest, duration=times, loop=0, quality=QUALITY)
    print(f"{args.output}: {len(frames)} frames, {args.output.stat().st_size // 1000} KB")


if __name__ == "__main__":
    main()
