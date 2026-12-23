"""Record what the running game puts into FIFO A and hold it against reference.wav.

python compare.py <record program> <rom> <reference.wav>. Exits with an error if the prompt is wrong.
"""

from __future__ import annotations

import hashlib
import platform
import subprocess
import sys
import wave
from pathlib import Path
from typing import NamedTuple

SAMPLES = 32_768
FRAMES = 70  # a little over a second
CLOCKS_A_SAMPLE = 512
FIFO_A, FIFO_B = 0x0400_00A0, 0x0400_00A4
TONE_CONTROLS = (0x0400_0064, 0x0400_006C, 0x0400_0074, 0x0400_007C)  # bit 15 starts a tone generator


class Write(NamedTuple):
    address: int
    size: int
    value: int
    clock: int
    queued: int
    tones: int


def record(program: str, rom: str) -> list[Write]:
    lines = subprocess.run([program, rom, str(FRAMES)], check=True, capture_output=True, text=True).stdout
    fields = (line.split() for line in lines.splitlines())
    return [Write(int(a, 16), int(s), int(v, 16), int(c), int(q), int(t)) for a, s, v, c, q, t in fields]


def starts_a_tone(write: Write) -> bool:
    """Whether any byte of the write sets the top bit of a tone generator's control register."""
    data = write.value.to_bytes(4, "little")[: write.size]
    return any(write.address + i - 1 in TONE_CONTROLS and byte & 0x80 for i, byte in enumerate(data))


def main(program: str, rom: str, reference: str) -> None:
    writes = record(program, rom)
    fed = [w for w in writes if w.address == FIFO_A]
    first = fed[0].clock
    second = [w for w in writes if w.clock < first + (SAMPLES + 1) * CLOCKS_A_SAMPLE]
    fed = fed[: SAMPLES // 4]
    sound = b"".join(w.value.to_bytes(4, "little") for w in fed)
    with wave.open(reference, "rb") as file:
        wanted = bytes(sample ^ 0x80 for sample in file.readframes(file.getnframes()))

    # The first request finds the queue empty; every later one must find samples left.
    lowest = min(w.queued for w in fed[4:])
    # Sample k is played k + 1 ticks after the first request.
    margin = min(first + (4 * i + 1) * CLOCKS_A_SAMPLE - w.clock for i, w in enumerate(fed))
    silent = next(i for i, sample in enumerate(sound) if sample)
    print(f"machine                          {platform.machine()}")
    print(f"ROM sha256                       {hashlib.sha256(Path(rom).read_bytes()).hexdigest()}")
    print(f"recorded samples sha256          {hashlib.sha256(sound).hexdigest()}")
    print(f"first sample handed over         clock {first}")
    print(f"index of first non-silent sample {silent}")
    print(f"fewest samples left at a refill  {lowest}")
    print(f"least time before a word is due  {margin} clocks")
    checks = {
        "the recording equals reference.wav": sound == wanted and len(sound) == SAMPLES,
        "FIFO A is written only in whole words": all(w.size == 4 for w in second if w.address & ~3 == FIFO_A),
        "FIFO A never runs dry": lowest > 0 and margin > 0,
        "FIFO B is not used": not any(w.address & ~3 == FIFO_B for w in second),
        "no tone generator is started": not any(starts_a_tone(w) for w in second),
        "no tone generator sounds": not any(w.tones for w in second),
    }
    for name, passed in checks.items():
        print(f"{'ok  ' if passed else 'FAIL'} {name}")
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main(*sys.argv[1:])
