"""Compare the submitted picture with the game's real first frame, pixel by pixel."""

from __future__ import annotations

import hashlib
import json
import struct
import zlib
from pathlib import Path

from PIL import Image

from interfaces import Check, Verdict
from interfaces.serialization import JsonObject

HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "first_frame.png"
NAME = "first_frame.png"
SIZE = (240, 160)
MODES = ("RGB", "RGBA", "P", "L", "LA", "1")
MAX_BYTES = 1024 * 1024
BAD_PNG = (OSError, SyntaxError, ValueError, EOFError, struct.error, zlib.error, Image.DecompressionBombError)


class BadPictureError(ValueError):
    """The submitted file is not a picture that can be compared."""


def read_picture(path: Path) -> bytes:
    """Red, green and blue of each pixel. Links are refused: they could point at the reference."""
    if path.is_symlink() or not path.is_file():
        raise BadPictureError("missing, or not an ordinary file")
    if path.stat().st_size > MAX_BYTES:
        raise BadPictureError("the file is too large")
    try:
        with Image.open(path, formats=["PNG"]) as image:
            # The header is checked before any pixel is unpacked.
            if image.size != SIZE:
                raise BadPictureError(f"{image.width} x {image.height} pixels, not {SIZE[0]} x {SIZE[1]}")
            if image.mode not in MODES:
                raise BadPictureError(f"the pixels are {image.mode}, not 8-bit RGB")
            pixels = image.convert("RGBA")
    except BadPictureError:
        raise
    except BAD_PNG as error:
        raise BadPictureError("not a readable PNG") from error
    if pixels.getchannel("A").getextrema() != (255, 255):
        raise BadPictureError("some pixels are transparent")
    return pixels.convert("RGB").tobytes()


def grade(submission: Path) -> Verdict:
    truth = read_picture(REFERENCE)
    try:
        mine = read_picture(submission / NAME)
    except BadPictureError as problem:
        metrics: JsonObject = {"percent_equal": 0.0, "similarity": 0.0}
        checks = (Check("the picture can be read", passed=False, detail=str(problem)),)
        return Verdict(passed=False, reward=0.0, summary=f"{NAME}: {problem}", checks=checks, metrics=metrics)

    total = SIZE[0] * SIZE[1]
    equal = sum(mine[i : i + 3] == truth[i : i + 3] for i in range(0, len(truth), 3))
    difference = sum(abs(a - b) for a, b in zip(mine, truth, strict=True)) / (255 * len(truth))
    exact = equal == total
    story = f"{equal} of {total} pixels are equal"
    return Verdict(
        passed=exact,
        reward=float(exact),
        summary=story,
        checks=(
            Check("the picture can be read", passed=True),
            Check("every pixel is equal", exact, story),
        ),
        metrics={
            "percent_equal": round(100 * equal / total, 3),
            # 1 is the same picture, 0 is black where it is white and white where it is black.
            "similarity": round(1 - difference, 4),
        },
    )


def require_pinned_rom(rom: Path, pin: Path) -> None:
    if hashlib.sha256(rom.read_bytes()).hexdigest() != pin.read_text(encoding="utf-8").strip():
        raise SystemExit("the ROM is not the one this task was made for, so nothing is graded")


def main(submission: Path = Path("/submission"), output: Path = Path("/verdict")) -> None:
    require_pinned_rom(HERE / "dendrology_battle.gba", HERE / "rom.sha256")
    verdict = grade(submission)
    (output / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
