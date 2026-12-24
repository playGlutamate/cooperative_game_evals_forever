"""How well does a net grow the carrot? `python look.py`, or `python look.py other.json` for another net.

Prints how many of 12 carrots of its own are right at each look, and draws look.png: three of the carrots, one
in each row.
"""

import sys
import time
from pathlib import Path
from statistics import fmean, median

import numpy as np
from evercarrot.field import Net, Numbers, colours, grow, net, one_cell
from PIL import Image
from trial import GROWN, HEALED, MARK, STAYED, Bite, count, live, nothing_grown, read

CARROTS = [
    (1, Bite(9, 8, 5)), (2, Bite(14, 12, 4)), (3, Bite(11, 11, cut=(1, 0))), (4, Bite(12, 5, 5)),
    (5, Bite(11, 17, 5)), (6, Bite(11, 10, cut=(0, -1))), (7, Bite(8, 13, 6)), (8, Bite(15, 9, 5)),
    (9, Bite(12, 12, cut=(-1, 1))), (10, Bite(11, 12, 6)), (11, Bite(13, 15, 3)),
    (12, Bite(10, 11, cut=(-2, -1))),
]  # fmt: skip
MOMENTS = (0, 8, 16, 32, GROWN, 200, STAYED, STAYED + 8, STAYED + 25, HEALED)
CELL, GAP = 6, 6


def strip(rule: Net, seed: int, bitten: Bite) -> list[Numbers]:
    """One life as pictures in a row. The bitten carrot comes right after the one that stayed."""
    field, seen = one_cell(), []
    for step in range(HEALED + 1):
        if step in MOMENTS:
            seen.append(colours(field))
        if step == STAYED:
            field = bitten.of(field)
            seen.append(colours(field))
        field = grow(field, rule, seed, step)
    return seen


def draw(rule: Net, path: str) -> None:
    rows = []
    for seed, bitten in CARROTS[:3]:
        cells = [
            np.pad(c[..., :3] + 1 - c[..., 3:], ((1, 0), (1, 0), (0, 0)), constant_values=0.8)
            for c in strip(rule, seed, bitten)
        ]
        rows.append(np.concatenate(cells, 1))
    image = np.clip(np.concatenate(rows) * 255, 0, 255).astype(np.uint8)
    picture = Image.fromarray(image)
    picture.resize((picture.width * CELL, picture.height * CELL), Image.Resampling.NEAREST).save(path)


def main() -> None:
    file = Path(sys.argv[1] if len(sys.argv) > 1 else "net.json")
    try:
        rule = net(read(file))
    except ValueError as error:
        sys.exit(str(error))
    began = time.monotonic()
    lives = [live(rule, seed, bitten) for seed, bitten in CARROTS]
    print(
        f"{file.name}, {len(lives)} carrots, {time.monotonic() - began:.0f} seconds. "
        f"A carrot is right at an error of {MARK:g} or less. An empty field has {nothing_grown():.4f}"
    )
    for n, (look, (right, needed)) in enumerate(count(lives).items()):
        wrong = [life[n] for life in lives]
        print(
            f"  {look:6}  {right:2} of {len(lives)} right, {needed} needed. "
            f"Error: median {median(wrong):.4f}, average {fmean(wrong):.4f}, worst {max(wrong):.4f}"
        )
    draw(rule, "look.png")
    print(
        "look.png: three carrots after "
        + ", ".join(map(str, MOMENTS[:7]))
        + " steps, bitten, and "
        + ", ".join(str(m - STAYED) for m in MOMENTS[7:])
        + " steps later"
    )


if __name__ == "__main__":
    main()
