"""Plays a run and stops the clock when the battle is decided: `python clock.py run.txt`.

A run is a text file. Each line is a number of frames and the buttons held during them, for example `4 A`,
`1 B+DOWN`, or `30 -` for no buttons. A line that starts with # is a comment.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from gba import Emulator, Key

ROM = Path(__file__).resolve().parent / "dendrology_battle.gba"
MAX_FRAMES = 20_000
MAX_BYTES = 64 * 1024
FRAME_RATE = 16_777_216 / 280_896
BUTTONS = {key.name: key for key in Key if key.name}
# The game keeps its state at 0x02000000, after the letters DNBT.
MAGIC_ADDRESS, STAGE_ADDRESS, RESULT_ADDRESS = 0x0200_0000, 0x0200_0006, 0x0200_0007
MAGIC, OVER, PINE_WON = b"DNBT", b"\x02", b"\x00"


class BadRunError(ValueError):
    """This is not a run that can be played."""


@dataclass(frozen=True, slots=True)
class Result:
    """`frames` counts from power-on to the first frame after which the battle is over, or to the end."""

    frames: int
    outcome: str


def read_file(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise BadRunError(f"{path.name} is missing or is not an ordinary file")
    if path.stat().st_size > MAX_BYTES:
        raise BadRunError(f"{path.name} has more than {MAX_BYTES} bytes")
    try:
        return path.read_bytes().decode("ascii")
    except UnicodeDecodeError:
        raise BadRunError(f"{path.name} is not plain text") from None


def read_run(text: str) -> list[Key]:
    """The buttons held in each frame."""
    held: list[Key] = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        words = line.split()
        if len(words) != 2 or not (words[0].isascii() and words[0].isdigit()) or len(words[0]) > 6:
            raise BadRunError(f"line {number} is not a number of frames and the buttons")
        keys = Key.NONE
        for name in () if words[1] == "-" else words[1].split("+"):
            if name not in BUTTONS:
                raise BadRunError(f"line {number}: the buttons are {', '.join(BUTTONS)}, or - for none")
            keys |= BUTTONS[name]
        if len(held) + int(words[0]) > MAX_FRAMES:
            raise BadRunError(f"a run has at most {MAX_FRAMES} frames")
        held += [keys] * int(words[0])
    if not held:
        raise BadRunError("the run is empty")
    return held


def play(rom: bytes, held: list[Key], after_frame: Callable[[int, Emulator], None] | None = None) -> Result:
    """From power-on. Input after the end of the battle is ignored."""
    console = Emulator(rom)
    console.reset()
    for frame, keys in enumerate(held, 1):
        console.set_keys(keys)
        console.run(draw=after_frame is not None)
        if after_frame:
            after_frame(frame, console)
        if console.read(STAGE_ADDRESS, 1) == OVER and console.read(MAGIC_ADDRESS, 4) == MAGIC:
            return Result(frame, "won" if console.read(RESULT_ADDRESS, 1) == PINE_WON else "lost")
    return Result(len(held), "not over")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        result = play(ROM.read_bytes(), read_run(read_file(Path(sys.argv[1]))))
    except (OSError, ValueError) as error:
        sys.exit(f"cannot play this: {error}")
    seconds = round(result.frames / FRAME_RATE, 2)
    print(json.dumps({"outcome": result.outcome, "frames": result.frames, "seconds": seconds}))


if __name__ == "__main__":
    main()
