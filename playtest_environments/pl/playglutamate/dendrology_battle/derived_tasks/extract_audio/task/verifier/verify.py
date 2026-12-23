"""Compare the submitted sound with the reference, sample by sample."""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

from interfaces import Check, Verdict
from interfaces.serialization import JsonObject

NAME = "first_second.wav"
REFERENCE = Path(__file__).with_name("reference.wav")
RATE, SAMPLES = 32_768, 32_768
MAX_BYTES = 64 * 1024
# PCM, channels, samples a second, bytes a second, bytes a sample, bits a sample
FORMAT = (1, 1, RATE, RATE, 1, 8)


class BadFile(ValueError):
    """The submission is not the kind of file that was asked for."""


def read_file(path: Path) -> bytes:
    """Links are refused: they could point at the verifier's own files."""
    if path.is_symlink() or not path.is_file():
        raise BadFile(f"{NAME} is missing or is not an ordinary file")
    with path.open("rb") as file:
        data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise BadFile(f"the file is larger than {MAX_BYTES} bytes")
    return data


def parse_wav(data: bytes) -> bytes:
    """The unsigned 8-bit samples. Chunks other than the format and the sound are skipped."""
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise BadFile("this is not a WAV file")
    if struct.unpack_from("<I", data, 4)[0] != len(data) - 8:
        raise BadFile("the size in the RIFF header is not the size of the file")
    chunks: dict[bytes, bytes] = {}
    at = 12
    while at < len(data):
        if at + 8 > len(data):
            raise BadFile("the file ends inside a chunk header")
        name, size = struct.unpack_from("<4sI", data, at)
        body = data[at + 8 : at + 8 + size]
        if len(body) != size:
            raise BadFile("a chunk is longer than the file")
        if name in chunks and name in (b"fmt ", b"data"):
            raise BadFile("the file has two format or data chunks")
        if name == b"data" and b"fmt " not in chunks:
            raise BadFile("the sound comes before its format")
        chunks[name] = body
        at += 8 + size + size % 2
    if b"fmt " not in chunks or b"data" not in chunks:
        raise BadFile("the format or the data chunk is missing")
    if len(chunks[b"fmt "]) < 16:
        raise BadFile("the format chunk is too short")
    found = struct.unpack_from("<HHIIHH", chunks[b"fmt "])
    if found != FORMAT:
        raise BadFile(
            "expected PCM (1), 1 channel, 32768 Hz, 8 bits, "
            f"found format {found[0]}, {found[1]} channels, {found[2]} Hz, {found[5]} bits"
        )
    return chunks[b"data"]


def compare(found: bytes, wanted: bytes) -> JsonObject:
    """Samples that are missing count as wrong, and as silence in `similarity`."""
    first = next((i for i, (a, b) in enumerate(zip(found, wanted, strict=False)) if a != b), None)
    if first is None and len(found) != len(wanted):
        first = min(len(found), len(wanted))
    equal = sum(a == b for a, b in zip(found, wanted, strict=False))
    padded = found[: len(wanted)].ljust(len(wanted), b"\x80")
    error = sum((a - b) ** 2 for a, b in zip(padded, wanted, strict=True))
    power = sum((b - 128) ** 2 for b in wanted)
    return {
        "samples_submitted": len(found),
        "first_difference": first,
        "percent_equal": round(100 * equal / len(wanted), 3),
        # 1 is the same sound; 0 is no nearer to it than silence is.
        "similarity": round(max(0.0, 1 - math.sqrt(error / power)), 4),
    }


def grade(submission: Path) -> Verdict:
    wanted = parse_wav(REFERENCE.read_bytes())
    asked, right = "the file has the format asked for", "every sample is equal"
    try:
        found = parse_wav(read_file(submission / NAME))
    except BadFile as problem:
        story = str(problem)
        checks = (Check(asked, passed=False, detail=story), Check(right, passed=False))
        return Verdict(passed=False, reward=0.0, summary=story, checks=checks)
    metrics = compare(found, wanted)
    passed = found == wanted
    if passed:
        story = f"all {SAMPLES} samples are equal"
    elif len(found) != SAMPLES:
        story = f"expected {SAMPLES} samples, found {len(found)}"
    else:
        share, first = metrics["percent_equal"], metrics["first_difference"]
        story = f"{share}% of samples are equal; the first difference is at {first}"
    checks = (Check(asked, passed=True), Check(right, passed, story))
    return Verdict(passed, float(passed), story, checks, metrics)


def main(submission: Path = Path("/submission"), output: Path = Path("/verdict")) -> None:
    (output / "verdict.json").write_text(json.dumps(grade(submission).to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
