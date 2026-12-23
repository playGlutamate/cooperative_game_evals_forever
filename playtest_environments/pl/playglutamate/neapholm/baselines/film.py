"""Makes the looping picture of a game from a list of orders, one day and one night at a time.

uv run python .../baselines/film.py docs/media/neapholm.webp
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from keeper import Island, Job, make_island, order
from neapholm.engine import NAMES, STAGES_PER_SHIP
from neapholm.picture import draw_scene, night_sea
from neapholm.scene import DAY_SEA, paint
from PIL import Image

SOLUTION = Path(__file__).resolve().parent.parent / "derived_tasks/hold_the_island/task/solution/actions.json"
SEED = 6
SIZE = (720, 480)
CROP = (75, 40, 1125, 740)
QUALITY = 76


def shoot(island: Island, sea: float = DAY_SEA, dusk: float = 0.0, ships: int = 0) -> Image.Image:
    return draw_scene(paint(island, sea, dusk, ships)).crop(CROP).resize(SIZE, Image.Resampling.LANCZOS)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    calls = json.loads(SOLUTION.read_text(encoding="utf-8"))
    island = make_island(SEED)
    frames, times = [shoot(island)], [900]
    for text in (line for call in calls for line in call["arguments"]["orders"]):
        job, _, tile = text.partition(" ")
        if job == Job.SLEEP:
            tide = night_sea(island.nights[island.night].tide)
            frames.append(shoot(island))
            times.append(260)
            # The great tides get the time they deserve.
            if island.nights[island.night].tide == 4 or island.night == 8:
                for share in (0.2, 0.4, 0.6, 0.8, 1.0):
                    ships = island.stages // STAGES_PER_SHIP if share == 1 else 0
                    frames.append(shoot(island, DAY_SEA + (tide - DAY_SEA) * share, 0.82 * share, ships))
                    times.append(900 if share == 1 else 130)
        order(island, Job(job), NAMES.get(tile))
    frames.append(shoot(island))
    times.append(2200)
    rest = frames[1:]
    frames[0].save(args.output, save_all=True, append_images=rest, duration=times, loop=0, quality=QUALITY)
    print(f"{args.output}: {len(frames)} frames, {args.output.stat().st_size // 1000} KB")


if __name__ == "__main__":
    main()
