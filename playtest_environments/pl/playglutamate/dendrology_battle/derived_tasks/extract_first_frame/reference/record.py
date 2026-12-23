"""Record the real first picture with the emulator, for the verifier: `uv run python <this file>`.

Build the emulator first (see the environment's README). `--check` only compares and writes nothing.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterator
from pathlib import Path

TASK = Path(__file__).resolve().parents[1] / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
REPOSITORY = next(p for p in ENVIRONMENT.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(ENVIRONMENT), str(REPOSITORY)]

from dendrology_battle.cartridge import ROM  # noqa: E402
from dendrology_battle.emulator import HEIGHT, WIDTH, Emulator, library_path  # noqa: E402
from PIL import Image  # noqa: E402

EMULATOR_BUILT = library_path().is_file()
REFERENCE = TASK / "verifier" / "first_frame.png"
FRAMES_TO_WAIT = 600


def frames() -> Iterator[bytes]:
    """Every frame from power-on as raw RGB, with no button pressed and no host answering the ROM."""
    emulator = Emulator(ROM.read_bytes())
    emulator.reset()
    for _ in range(FRAMES_TO_WAIT):
        emulator.run()
        yield emulator.picture()


def colours(frame: bytes) -> int:
    return len({frame[i : i + 3] for i in range(0, len(frame), 3)})


def first_picture() -> bytes:
    return next(frame for frame in frames() if colours(frame) > 2)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the committed picture differs")
    picture = Image.frombytes("RGB", (WIDTH, HEIGHT), first_picture())
    if not parser.parse_args().check:
        picture.save(REFERENCE, optimize=True)
        return
    with Image.open(REFERENCE) as committed:
        same = committed.mode == "RGB" and committed.tobytes() == picture.tobytes()
    if not same:
        sys.exit("the committed picture is not the first one of this ROM")
    print("the committed picture is right")


if __name__ == "__main__":
    main()
