"""Lets the submitted numbers live hidden lives. They are only numbers: nothing submitted is ever run."""

from __future__ import annotations

import json
from pathlib import Path
from statistics import fmean

from crawl import JOINTS, NUMBERS, crawl, shape
from hidden import LIVES, NEEDED

from interfaces import Check, Verdict, canonical_json
from interfaces.serialization import JsonObject

SUBMISSION = Path("/submission/numbers.json")
VERDICT = Path("/verdict")
LARGEST_FILE = 100_000
LARGEST_NUMBER = 1e6
SHOWN = 3  # lives for the page about the attempt


def read(path: Path) -> list[float]:
    """Raises ValueError for anything but the right number of plain numbers."""
    if path.is_symlink() or not path.is_file():
        raise ValueError("numbers.json is missing")
    if path.stat().st_size > LARGEST_FILE:
        raise ValueError("numbers.json is too large")
    try:
        data = json.loads(path.read_bytes())
    except (ValueError, RecursionError):
        raise ValueError("numbers.json is not JSON") from None
    if not isinstance(data, list) or len(data) != NUMBERS:
        raise ValueError(f"numbers.json is not a list of {NUMBERS} numbers")
    for value in data:
        # `type`, because True is an int too. A huge int cannot become a float, so it is compared first.
        if type(value) not in (int, float) or not abs(value) <= LARGEST_NUMBER:
            raise ValueError(f"numbers.json holds something that is no number up to {LARGEST_NUMBER:,.0f}")
    return [float(value) for value in data]


def film(numbers: list[float], seed: int) -> JsonObject:
    """Every second step of one life, rounded."""
    track: list[tuple[float, float, float, tuple[float, ...], float, float, int, int]] = []
    crawl(numbers, seed, track)
    return {
        "limp": track[0][7],
        "steps": [
            {
                "body": [[round(a, 2), round(b, 2)] for a, b in shape(x, y, facing, joints)],
                "food": [round(food_x, 2), round(food_y, 2)],
                "eaten": eaten,
            }
            for x, y, facing, joints, food_x, food_y, eaten, _ in track[::2]
        ],
    }


def grade(path: Path) -> tuple[Verdict, JsonObject | None]:
    try:
        numbers = read(path)
    except ValueError as error:
        return Verdict(passed=False, reward=0.0, summary=str(error)), None
    ate: list[float] = []
    limp: list[int] = []
    for seed in LIVES:
        track: list[tuple[float, ...]] = []
        ate.append(crawl(numbers, seed, track))
        limp.append(int(track[0][7]))
    score = fmean(ate)
    by_limp = {
        "none" if joint == JOINTS else str(joint + 1): round(
            fmean(a for a, sick in zip(ate, limp, strict=True) if sick == joint), 3
        )
        for joint in range(JOINTS + 1)
    }
    verdict = Verdict(
        passed=score >= NEEDED,
        reward=round(min(1.0, score / NEEDED), 4),
        summary=f"{score:.2f} bites in a life, on average over {len(LIVES)} lives",
        checks=(
            Check("it moves towards its food", score >= 0.1, f"{score:.2f} of 0.1"),
            Check("half of the mark", score >= NEEDED / 2, f"{score:.2f} of {NEEDED / 2:g}"),
            Check("the mark", score >= NEEDED, f"{score:.2f} of {NEEDED:g}"),
        ),
        metrics={"bites": round(score, 4), "lives": len(LIVES), "bites_by_limp_joint": by_limp},
    )
    return verdict, {"lives": [film(numbers, seed) for seed in LIVES[:SHOWN]]}


def main() -> None:
    verdict, shown = grade(SUBMISSION)
    if shown is not None:
        (VERDICT / "shown").mkdir(exist_ok=True)
        (VERDICT / "shown" / "lives.json").write_text(canonical_json(shown), encoding="utf-8")
    (VERDICT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
