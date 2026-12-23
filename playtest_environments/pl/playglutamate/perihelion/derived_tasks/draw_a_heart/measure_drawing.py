"""Measure a drawing without Docker: `uv run python <this file> <heart.json> [picture.png]`."""

from __future__ import annotations

import json
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent
ENVIRONMENT = TASK.parents[1] / "environment"
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(TASK / "task" / "workspace"), str(ENVIRONMENT), str(REPOSITORY)]

from measure import MAX_GAP, MAX_WORST, BadDrawingError, draw, measure, read_drawing  # noqa: E402


def main() -> None:
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    try:
        drawing = read_drawing(Path(sys.argv[1]))
        flight = draw(drawing)
        found = measure(flight.path)
    except BadDrawingError as error:
        sys.exit(f"cannot measure this: {error}")
    answer: dict[str, float | str] = {
        key: round(getattr(found, key), 3) for key in ("distance", "trail", "heart", "worst", "gap")
    }
    if found.gap > MAX_GAP:
        answer["problem"] = f"the ends of the trail are {found.gap:.0f} units apart, {MAX_GAP:g} at most"
    elif found.worst > MAX_WORST:
        answer["problem"] = (
            f"one point is {found.worst:.0f} units off, {MAX_WORST:g} at most: a hole or a tail"
        )
    print(json.dumps(answer))
    if len(sys.argv) == 3:
        from picture import picture

        picture(drawing, flight).save(sys.argv[2])


if __name__ == "__main__":
    main()
