"""Have the submitted painter draw hidden worlds, and count the right pixels. It runs only in the jail."""

from __future__ import annotations

import base64
import binascii
import gzip
import json
import struct
import zlib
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
LARGE = 100_000  # bytes for one kept picture

type Picture = np.ndarray[Any, Any]


def read_picture(answer: bytes, shape: tuple[int, ...]) -> Picture | None:
    try:
        raw = base64.b64decode(answer, validate=True)
    except (binascii.Error, ValueError):
        return None
    return np.frombuffer(raw, np.uint8).reshape(shape) if len(raw) == np.prod(shape) else None


def right(answer: bytes, truth: Picture) -> float:
    """The share of right pixels. What is no picture of this size has none."""
    picture = read_picture(answer, truth.shape)
    if picture is None:
        return 0.0
    return float((np.abs(picture.astype(int) - truth).max(2) <= NEAR).mean())


def png(picture: Picture) -> bytes:
    """Every pixel as it is. There is no Pillow here, and the standard library is enough."""
    high, wide, _ = picture.shape

    def chunk(name: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    rows = np.concatenate([np.zeros((high, 1), np.uint8), picture.reshape(high, -1)], axis=1)
    head = chunk(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 2, 0, 0, 0))
    return (
        b"\x89PNG\r\n\x1a\n" + head + chunk(b"IDAT", zlib.compress(rows.tobytes(), 9)) + chunk(b"IEND", b"")
    )


def keep(answer: bytes, shape: tuple[int, ...], number: int) -> None:
    """For the page that shows the attempt: the picture as drawn, or half as sharp if the file is big."""
    picture = read_picture(answer, shape)
    if picture is None:
        return
    data = png(picture)
    if len(data) > LARGE:
        data = png(picture[::2, ::2])
    (VERDICT / "shown").mkdir(exist_ok=True)
    (VERDICT / "shown" / f"picture_{number:02}.png").write_bytes(data)


def draw_world(world: JsonObject, cameras: list[JsonObject], done: int = 0) -> tuple[list[float], list[str]]:
    """The share of right pixels in each picture, after `done` others. One that fails costs only itself."""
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
                true = truth.draw(camera)
                shares.append(right(answer, true))
                keep(answer, true.shape, done + len(shares))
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
        some, failed = draw_world(json.loads(gzip.decompress(file.read_bytes())), cameras, len(shares))
        shares += some
        problems += failed
    return summarise(shares, problems)


if __name__ == "__main__":
    (VERDICT / "verdict.json").write_text(json.dumps(grade().to_json(), indent=2), encoding="utf-8")
