"""Write the task's files: eight runs of seven shuffled pictures, and the truth. Needs Node with Playwright.

uv run python make_task.py                # everything
uv run python make_task.py --no-pictures  # the truth alone; pictures differ a little between graphics drivers
"""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from choose import LETTERS, choose, ending
from PIL import Image
from recordings import GAME, RUNS, film_of

TASK = Path(__file__).resolve().parent.parent / "task"
WIDTH, HEIGHT = 576, 360


def shuffled(film: dict[str, Any], seed: int) -> dict[str, int]:
    """Which frame each letter shows. Never in order, and the end is never last."""
    moments, rng = choose(film, seed), random.Random(f"letters {seed}")
    while True:
        mixed = rng.sample(moments, len(moments))
        if mixed[-1] != moments[-1] and mixed[0] != moments[0]:
            return dict(zip(LETTERS, mixed, strict=True))


def take_pictures(film: dict[str, Any], frames: dict[str, int], folder: Path) -> None:
    sys.path.insert(0, str(GAME / "environment" / "web"))
    from film_page import build_page

    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as name:
        scratch = Path(name)
        (scratch / "page.html").write_text(build_page(json.dumps(film).encode(), "Nobody"), encoding="utf-8")
        plan = {"width": WIDTH, "height": HEIGHT, "frames": frames}
        (scratch / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        script = Path(__file__).with_name("photograph.js")
        subprocess.run(["node", script, scratch / "page.html", scratch / "plan.json", scratch], check=True)
        for letter in frames:
            with Image.open(scratch / f"{letter}.png") as image:
                small = image.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            small.save(folder / f"{letter}.jpg", quality=86)


def answer(film: dict[str, Any], frames: dict[str, int]) -> dict[str, str]:
    return {"order": "".join(sorted(frames, key=frames.__getitem__)), "ended_by": ending(film)}


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--no-pictures", action="store_true")
    args = parser.parse_args()
    truth = {}
    for number, (_, seed) in enumerate(RUNS, 1):
        film = film_of(number)
        frames = shuffled(film, seed)
        truth[f"run_{number}"] = answer(film, frames)
        if not args.no_pictures:
            take_pictures(film, frames, TASK / "workspace" / "pictures" / f"run_{number}")
        print(f"run_{number}", truth[f"run_{number}"], frames)
    (TASK / "verifier" / "truth.json").write_text(json.dumps(truth, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
