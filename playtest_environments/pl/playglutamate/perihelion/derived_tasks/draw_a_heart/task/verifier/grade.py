"""Fly the submitted solar system on our own copy of the game, and measure the trail."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from measure import (
    MAX_GAP,
    MAX_WORST,
    SMALLEST,
    BadDrawingError,
    Drawing,
    Measured,
    draw,
    measure,
    read_drawing,
)
from perihelion.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION
from perihelion.physics import Flight
from picture import picture
from PIL import Image

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict

PASS_DISTANCE, FULL_MARKS_DISTANCE = 5.0, 1.0
FRAME, CLIP_FRAMES = (640, 360), 48


def judge(drawing: Drawing, found: Measured) -> Verdict:
    near = found.distance <= PASS_DISTANCE
    passed = near and found.is_whole
    reward = min(1.0, FULL_MARKS_DISTANCE / max(found.distance, FULL_MARKS_DISTANCE))
    if not found.is_whole:  # never more than a whole drawing that just misses the mark
        reward = min(reward, FULL_MARKS_DISTANCE / PASS_DISTANCE)
    planets = len(drawing.level.bodies)
    story = f"a heart {found.distance:.2f} units off, with {planets} planets"
    if near and not passed:
        story += ", but with a hole or a tail"
    closes, worst = f"{found.gap:.1f} units apart", f"the worst point is {found.worst:.1f} units off"
    return Verdict(
        passed=passed,
        reward=round(reward, 4),
        summary=story,
        checks=(
            Check("the comet flies", passed=True, detail=f"{drawing.seconds:g} seconds"),
            Check(f"at most {PASS_DISTANCE:g} units off", near, f"{found.distance:.2f} units off"),
            Check(f"the ends are at most {MAX_GAP:g} units apart", found.gap <= MAX_GAP, closes),
            Check(f"no point is more than {MAX_WORST:g} units off", found.worst <= MAX_WORST, worst),
        ),
        metrics={
            "distance": round(found.distance, 3),
            "trail_to_heart": round(found.trail, 3),
            "heart_to_trail": round(found.heart, 3),
            "worst_point": round(found.worst, 2),
            "gap": round(found.gap, 2),
            "planets": planets,
        },
    )


def film(drawing: Drawing, flight: Flight, folder: Path) -> None:
    """The system before the launch, and the flight on the way to the finished picture."""

    def save(shown: Image.Image, name: str) -> None:
        small = shown.resize(FRAME, Image.Resampling.LANCZOS)
        small.quantize(255, Image.Quantize.FASTOCTREE).save(folder / name, optimize=True)

    folder.mkdir(exist_ok=True)
    end = len(flight.path) - 1
    save(picture(drawing, flight, 0), "0000.png")
    for i in range(CLIP_FRAMES):
        save(picture(drawing, flight, end * i // CLIP_FRAMES), f"0001_{i:03}.png")
    save(picture(drawing, flight), "0001.png")


def recording(drawing: Drawing, verdict: Verdict) -> Replay:
    outcome = Status.WON if verdict.passed else Status.LOST
    launch = {"angle": round(drawing.angle, 2), "power": round(drawing.power, 2)}
    planets = len(drawing.level.bodies)
    words = f"One launch, {planets} planets, {drawing.seconds:.0f} seconds of flight. Nobody steers."
    step = ReplayStep(Action("launch", args=launch), {"status": outcome.value}, words)
    # This level is not one of the environment's own, so the environment cannot play it back.
    return Replay(
        ENVIRONMENT_ID, ENVIRONMENT_VERSION, {"status": "playing"}, (step,), outcome, {"resimulate": False}
    )


def with_round_planets(drawing: Drawing) -> Drawing:
    """The game draws planets of whole sizes only."""
    bodies = tuple(replace(b, radius=max(SMALLEST, round(b.radius))) for b in drawing.level.bodies)
    return replace(drawing, level=replace(drawing.level, bodies=bodies))


def main(source: Path = Path("/submission/heart.json"), output: Path = Path("/verdict")) -> None:
    try:
        drawing = read_drawing(source)
        flight = draw(drawing)
        verdict = judge(drawing, measure(flight.path))
    except BadDrawingError as error:
        check = Check("the comet flies", passed=False, detail=str(error))
        verdict = Verdict(passed=False, reward=0.0, summary=str(error), checks=(check,))
    else:
        film(with_round_planets(drawing), flight, output / "frames")
        text = json.dumps(recording(drawing, verdict).to_json())
        (output / "replay.json").write_text(text, encoding="utf-8")
    (output / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
