"""Compare the submitted places with the true ones, photo by photo."""

from __future__ import annotations

import json
import math
from pathlib import Path

from interfaces import Check, Verdict

TRUTH = Path(__file__).with_name("truth.json")
MAX_BYTES = 64 * 1024
NEAR, FAR = 1.5, 8.0  # blocks: full marks up to the first, none from the second
STRAIGHT, ASKEW = 10.0, 45.0  # degrees, likewise
NEEDED = 10

type Place = dict[str, float]


def read_answer(path: Path) -> tuple[dict[str, Place], str]:
    """The usable places in the file, and what is wrong with the rest."""
    # Links are refused: they could point at the verifier's own files.
    if path.is_symlink() or not path.is_file():
        return {}, "answer.json is missing or is not an ordinary file"
    with path.open("rb") as file:
        raw = file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        return {}, "answer.json is too large"
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return {}, "answer.json is not valid JSON"
    if not isinstance(data, dict):
        return {}, "answer.json must be an object with one entry for each photo"
    places, bad = {}, []
    for name, place in data.items():
        if usable(place):
            places[name] = {key: float(place[key]) for key in ("x", "z", "facing")}
        else:
            bad.append(str(name)[:20])
    return places, f"no usable numbers for {', '.join(sorted(bad)[:5])}" if bad else ""


def usable(place: object) -> bool:
    if not isinstance(place, dict):
        return False
    numbers = [place.get(key) for key in ("x", "z", "facing")]
    return all(type(n) in (int, float) and abs(n) < 1e6 for n in numbers)


def fall(value: float, full: float, none: float) -> float:
    return min(1.0, max(0.0, (none - value) / (none - full)))


def score_photo(guess: Place | None, truth: Place) -> tuple[float, bool]:
    """From 0 to 1, and whether the photo is found. The direction is worth nothing without the place."""
    if guess is None:
        return 0.0, False
    away = math.hypot(guess["x"] - truth["x"], guess["z"] - truth["z"])
    turned = abs((guess["facing"] - truth["facing"] + 180) % 360 - 180)
    score = fall(away, NEAR, FAR) * (0.5 + 0.5 * fall(turned, STRAIGHT, ASKEW))
    return score, away <= NEAR and turned <= STRAIGHT


def grade(submission: Path) -> Verdict:
    truth: dict[str, Place] = json.loads(TRUTH.read_text(encoding="utf-8"))
    places, problem = read_answer(submission / "answer.json")
    scores = {name: score_photo(places.get(name), place) for name, place in truth.items()}
    found = sum(hit for _, hit in scores.values())
    reward = round(sum(score for score, _ in scores.values()) / len(scores), 4)
    checks = (
        Check("answer.json can be read", bool(places) and not problem, problem),
        Check(f"at least {NEEDED} photos are found", found >= NEEDED, f"{found} of {len(truth)}"),
    )
    metrics = {"photos_found": found, "photos_answered": len(places.keys() & truth.keys())}
    summary = f"found {found} of {len(truth)} photos" + (f"; {problem}" if problem else "")
    return Verdict(found >= NEEDED, reward, summary, checks, metrics)


def main(submission: Path = Path("/submission"), output: Path = Path("/verdict")) -> None:
    verdict = grade(submission)
    (output / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")
    # The answer as it was graded, for the page that shows the attempt.
    truth = json.loads(TRUTH.read_text(encoding="utf-8"))
    places, _ = read_answer(submission / "answer.json")
    (output / "shown").mkdir(exist_ok=True)
    answer = {name: places[name] for name in truth if name in places}
    (output / "shown" / "answer.json").write_text(json.dumps(answer, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
