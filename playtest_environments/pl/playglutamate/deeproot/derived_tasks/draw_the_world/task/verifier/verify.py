"""Have the submitted painter draw hidden worlds, and count the right pixels. It runs only in the jail."""

from __future__ import annotations

import base64
import binascii
import gzip
import json
from pathlib import Path
from typing import Any

import numpy as np
from jail import Program, Refused, Stopped, install
from truth import Painter

from interfaces import Check, Verdict
from interfaces.serialization import JsonObject

SUBMISSION = Path("/submission/painter")
VERDICT = Path("/verdict")
HIDDEN = Path(__file__).resolve().parent / "hidden"
READY_SEC, PICTURE_SEC = 20.0, 10.0
NEAR = 3  # how far red, green and blue may each be off
GOOD, NEEDED = 0.98, 18

type Picture = np.ndarray[Any, Any]


def right(answer: bytes, truth: Picture) -> float:
    """The share of right pixels. What is no picture of this size has none."""
    try:
        raw = base64.b64decode(answer, validate=True)
    except (binascii.Error, ValueError):
        return 0.0
    if len(raw) != truth.size:
        return 0.0
    picture = np.frombuffer(raw, np.uint8).reshape(truth.shape).astype(int)
    return float((np.abs(picture - truth).max(2) <= NEAR).mean())


def draw_world(world: JsonObject, cameras: list[JsonObject]) -> tuple[list[float], list[str]]:
    """The share of right pixels in each picture. A picture that fails costs only itself."""
    truth, first = Painter(world), json.dumps(world, separators=(",", ":")).encode()
    shares: list[float] = []
    problems: list[str] = []
    while len(shares) < len(cameras):
        with Program() as program:
            try:
                if program.ask(first, READY_SEC) != b"ready":
                    raise Stopped("it wrote where only pictures belong")
            except Stopped as stopped:
                # It would not get ready for the next picture either.
                missing = len(cameras) - len(shares)
                return shares + [0.0] * missing, [*problems, *[str(stopped)] * missing]
            for camera in cameras[len(shares) :]:
                try:
                    answer = program.ask(json.dumps(camera).encode(), PICTURE_SEC)
                except Stopped as stopped:
                    shares.append(0.0)
                    problems.append(str(stopped))
                    break
                if not answer:
                    problems.append("draw() returned no picture of the right size and type")
                shares.append(right(answer, truth.draw(camera)))
    return shares, problems


def summarise(shares: list[float], problems: list[str]) -> Verdict:
    good, average = sum(share >= GOOD for share in shares), sum(shares) / len(shares)
    summary = f"{good} of {len(shares)} pictures are right, {average:.1%} of all pixels"
    if problems:
        summary += f"; {len(problems)} pictures failed, the first because {problems[0]}"
    checks = (
        Check("every picture was drawn in time", not problems, problems[0] if problems else ""),
        Check(f"at least {NEEDED} pictures have {GOOD:.0%} right pixels", good >= NEEDED, f"{good}"),
    )
    metrics: JsonObject = {"pictures_right": good, "right_pixels": [round(share, 4) for share in shares]}
    return Verdict(good >= NEEDED, round(average, 4), summary, checks, metrics)


def grade() -> Verdict:
    try:
        install(SUBMISSION)
    except Refused as error:
        return Verdict(passed=False, reward=0.0, summary=str(error))
    shares: list[float] = []
    problems: list[str] = []
    for file in sorted(HIDDEN.glob("world_*.json.gz")):
        cameras = json.loads(file.with_name(file.name.replace("world", "cameras")[:-3]).read_text("utf-8"))
        some, failed = draw_world(json.loads(gzip.decompress(file.read_bytes())), cameras)
        shares += some
        problems += failed
    return summarise(shares, problems)


if __name__ == "__main__":
    (VERDICT / "verdict.json").write_text(json.dumps(grade().to_json(), indent=2), encoding="utf-8")
