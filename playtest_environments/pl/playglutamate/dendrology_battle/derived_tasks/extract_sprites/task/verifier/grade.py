"""Compare each submitted sprite with the original, pixel by pixel."""

from __future__ import annotations

import hashlib
import json
import struct
import zlib
from pathlib import Path

from PIL import Image

from interfaces import Check, Verdict

HERE = Path(__file__).resolve().parent
REFERENCES = HERE / "sprites"
NAMES = ("white_pine_front", "white_pine_back", "ginkgo_front", "ginkgo_back")
SIZE = (64, 64)
MAX_BYTES = 1024 * 1024
BAD_PNG = (OSError, SyntaxError, ValueError, EOFError, struct.error, zlib.error, Image.DecompressionBombError)

type Pixel = tuple[int, int, int, int]


class BadPictureError(ValueError):
    """The submitted file is not a picture that can be compared."""


def read_sprite(path: Path) -> list[Pixel]:
    """The pixels from the top left. Links are refused: they could point at the references."""
    if path.is_symlink() or not path.is_file():
        raise BadPictureError("missing, or not an ordinary file")
    if path.stat().st_size > MAX_BYTES:
        raise BadPictureError("the file is too large")
    try:
        with Image.open(path, formats=["PNG"]) as image:
            # The header is checked before any pixel is unpacked.
            if image.size != SIZE:
                raise BadPictureError(f"{image.width} x {image.height} pixels, not 64 x 64")
            if image.mode != "RGBA":
                raise BadPictureError(f"the pixels are {image.mode}, not RGBA")
            data = image.tobytes()
    except BadPictureError:
        raise
    except BAD_PNG as error:
        raise BadPictureError("not a readable PNG") from error
    # Whatever colour hides under a fully transparent pixel does not matter.
    return [(r, g, b, a) if a else (0, 0, 0, 0) for r, g, b, a in struct.iter_unpack("4B", data)]


def compare(name: str, submission: Path) -> tuple[Check, float]:
    """The check, and the percentage of equal pixels."""
    truth = read_sprite(REFERENCES / f"{name}.png")
    try:
        mine = read_sprite(submission / f"{name}.png")
    except BadPictureError as problem:
        return Check(f"{name}.png is exact", passed=False, detail=str(problem)), 0.0
    equal = sum(a == b for a, b in zip(mine, truth, strict=True))
    detail = f"{equal} of {len(truth)} pixels are equal"
    return Check(f"{name}.png is exact", equal == len(truth), detail), round(100 * equal / len(truth), 2)


def grade(submission: Path) -> Verdict:
    results = {name: compare(name, submission) for name in NAMES}
    exact = sum(check.passed for check, _ in results.values())
    return Verdict(
        passed=exact == len(NAMES),
        reward=exact / len(NAMES),
        summary=f"{exact} of {len(NAMES)} sprites are exact",
        checks=tuple(check for check, _ in results.values()),
        metrics={f"{name}_percent_equal": percent for name, (_, percent) in results.items()},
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
