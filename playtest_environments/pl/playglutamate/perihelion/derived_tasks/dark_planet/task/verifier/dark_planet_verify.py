"""Compares the claimed orbit with the real one, then flies the launch through the real system."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

from perihelion.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, clean_aim
from perihelion.physics import STEPS_PER_SECOND, Body, Clockwork, End, Flight, Orbit, fly, load_level
from perihelion.render import scene
from PIL import Image

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json

SUBMISSION = Path("/submission/solution.json")
OUTPUT = Path("/verdict")
LEVEL = load_level(Path(__file__).resolve().parent / "dark_planet.json")
DARK = LEVEL.bodies[2]
MAX_BYTES = 20_000
SECONDS = 12
MAX_MISS = 15.0
MAX_MASS_ERROR = 0.05
FRAME = (640, 360)
CLIP_FRAMES = 24
FIELDS = ("orbit_radius", "phase", "period", "mass", "angle", "power")


class InvalidAnswerError(ValueError):
    """The file is not an answer in the form the prompt asks for."""


@dataclass(frozen=True, slots=True)
class Answer:
    planet: Body
    angle: float
    power: float


def read_answer(path: Path) -> Answer:
    if not path.is_file():
        raise InvalidAnswerError("solution.json is missing")
    if path.stat().st_size > MAX_BYTES:
        raise InvalidAnswerError("solution.json is too large")
    try:
        data = json.loads(path.read_bytes())
    except (ValueError, RecursionError) as error:
        raise InvalidAnswerError("solution.json is not valid JSON") from error
    if not isinstance(data, dict):
        raise InvalidAnswerError("solution.json is not a JSON object")
    values: dict[str, float] = {}
    for field in FIELDS:
        value = data.get(field)
        # The limit also keeps whole numbers too large for a float out of the arithmetic below.
        if isinstance(value, bool) or not isinstance(value, int | float) or not abs(value) <= 1e12:
            raise InvalidAnswerError(f"{field} is not a usable number")
        values[field] = float(value)
    if abs(values["period"]) < 0.1:
        raise InvalidAnswerError("period is too close to 0")
    try:
        angle, power = clean_aim(values["angle"] % 360.0, values["power"])
    except ValueError as error:
        raise InvalidAnswerError(str(error)) from error
    star = LEVEL.bodies[0]
    orbit = Orbit(star.x, star.y, values["orbit_radius"], values["phase"] % 360.0, values["period"])
    return Answer(Body(0.0, 0.0, DARK.radius, values["mass"], DARK.look, orbit), angle, power)


def worst_miss(claimed: Body) -> float:
    """The largest distance between the claimed and the real planet at any step.

    Every step counts: an orbit with extra whole turns between two samples would look right at both.
    """
    clock = Clockwork((claimed, DARK))
    worst = math.dist(*clock.places())
    for _ in range(SECONDS * STEPS_PER_SECOND):
        clock.tick()
        worst = max(worst, math.dist(*clock.places()))
    return worst


def judge(answer: Answer, flight: Flight) -> Verdict:
    miss = worst_miss(answer.planet)
    mass_error = abs(answer.planet.mass / DARK.mass - 1)
    found = miss <= MAX_MISS and mass_error <= MAX_MASS_ERROR
    used = flight.end is End.CLEARED
    rings = f"{len(flight.rings)} of {len(LEVEL.rings)} rings, {flight.end.value}"
    detail = f"at most {miss:.1f} units away, mass off by {mass_error:.1%}"
    return Verdict(
        passed=found and used,
        reward=0.5 * found + 0.5 * used,
        summary=f"planet {'found' if found else 'not found'}, launch threaded {rings}",
        checks=(
            Check("answer is valid", passed=True),
            Check("the dark planet is found", passed=found, detail=detail),
            Check("the launch threads every ring", passed=used, detail=rings),
        ),
        metrics={
            "planet_miss_units": round(miss, 2),
            "mass_error_percent": round(mass_error * 100, 2),
            "rings_threaded": len(flight.rings),
        },
    )


def grade(path: Path) -> tuple[Verdict, Answer | None, Flight | None]:
    try:
        answer = read_answer(path)
    except InvalidAnswerError as error:
        checks = (Check("answer is valid", passed=False, detail=str(error)),)
        return Verdict(passed=False, reward=0.0, summary=f"no answer: {error}", checks=checks), None, None
    flight = fly(LEVEL, answer.angle, answer.power)
    return judge(answer, flight), answer, flight


def build_replay(verdict: Verdict, answer: Answer, flight: Flight) -> Replay:
    outcome = Status.WON if verdict.passed else Status.LOST
    before = {"launch": None, "status": Status.PLAYING.value}
    launch = {"angle": answer.angle, "power": answer.power}
    after = {
        "launch": {**launch, "rings": [number for number, _ in flight.rings], "end": flight.end.value},
        "status": outcome.value,
    }
    step = ReplayStep(Action("launch", args=launch), after, verdict.summary)
    # This level is not one of the environment's own, so the environment cannot play it back.
    meta = {"resimulate": False}
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, before, (step,), outcome, meta)


def write_frames(folder: Path, flight: Flight) -> None:
    """The system as the agent knew it, then the flight, with the dark planet in view."""

    def save(picture: Image.Image, name: str) -> None:
        small = picture.resize(FRAME, Image.Resampling.LANCZOS)
        small.quantize(255, Image.Quantize.FASTOCTREE).save(folder / name, optimize=True)

    folder.mkdir(parents=True, exist_ok=True)
    save(scene(replace(LEVEL, bodies=LEVEL.bodies[:2]), ()), "0000.png")
    end = len(flight.path) - 1
    for i in range(CLIP_FRAMES):
        save(scene(LEVEL, (flight,), end * i // CLIP_FRAMES), f"0001_{i:03}.png")
    save(scene(LEVEL, (flight,)), "0001.png")


def main() -> None:
    verdict, answer, flight = grade(SUBMISSION)
    if answer is not None and flight is not None:
        replay = build_replay(verdict, answer, flight)
        (OUTPUT / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
        write_frames(OUTPUT / "frames", flight)
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
