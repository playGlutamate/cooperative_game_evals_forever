"""Render the ten images the agent sees: `python render_views.py [--out FOLDER] [--coverage]`.

Run it after changing the level, the sprites or a camera. `--coverage` prints what each image shows.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENVIRONMENT = HERE.parents[2] / "environment"
REPO = HERE.parents[6]
sys.path[:0] = [str(p) for p in (HERE, ENVIRONMENT, REPO) if str(p) not in sys.path]

from carrot_count_sheep.engine import Board, load_level  # noqa: E402
from scene import BODY, DIGIT, SIGN, Camera, render, tile_tag, visible_pixels  # noqa: E402

LEVEL = ENVIRONMENT / "levels" / "level_01.txt"
IMAGES = HERE.parent / "task" / "workspace" / "images"

VIEWS: tuple[Camera, ...] = (
    Camera((0.5, 5.4, 1.3), (2.4, 2.2, 0.35), 50),
    Camera((7.0, 4.62, 1.15), (3.4, 4.75, 0.2), 48),
    Camera((7.3, 0.9, 1.5), (5.3, 3.4, 0.15), 48),
    Camera((0.3, 1.5, 1.15), (3.2, 3.5, 0.2), 48),
    Camera((4.3, 8.8, 2.6), (6.0, 4.0, 0.2), 44),
    Camera((3.2, -1.2, 2.6), (1.9, 3.0, 0.2), 42),
    Camera((4.9, 6.4, 2.8), (4.6, 4.3, 0.1), 52),
    Camera((-1.5, 5.6, 2.2), (2.2, 7.0, 0.0), 50),
    Camera((9.6, 5.0, 2.4), (6.0, 6.6, 0.0), 50),
    Camera((9.0, 2.6, 2.2), (4.8, 0.8, 0.2), 46),
)


def file_name(index: int) -> str:
    return f"view_{index + 1:02d}.png"


def coverage(board: Board, camera: Camera) -> tuple[list[str], list[str]]:
    """Tiles shown (as map rows with pixel counts) and what can be read on them."""
    seen = visible_pixels(board, camera)
    rows = []
    for y in range(board.height):
        rows.append(" ".join(f"{seen.get(tile_tag(x, y), 0):6d}" for x in range(board.width)))
    names = {BODY: "body", DIGIT: "number", SIGN: "sign"}
    marks = [
        f"{names[tag & 0xF00]} at column {((tag & 0xFF) - 1) & 15} row {((tag & 0xFF) - 1) >> 4}: {count}"
        for tag, count in sorted(seen.items())
        if tag & 0xF00
    ]
    return rows, marks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=IMAGES)
    parser.add_argument("--coverage", action="store_true")
    args = parser.parse_args()
    board = load_level(LEVEL)
    args.out.mkdir(parents=True, exist_ok=True)
    for index, camera in enumerate(VIEWS):
        render(board, camera).save(args.out / file_name(index), "PNG", optimize=True)
        print(f"{file_name(index)} heading {camera.heading:.0f}")
        if args.coverage:
            rows, marks = coverage(board, camera)
            print("\n".join([*rows, *marks]))


if __name__ == "__main__":
    main()
