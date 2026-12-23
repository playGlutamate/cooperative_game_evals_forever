"""Play one battle of one ROM and record it, button by button.

The grader records the original itself. A submitted ROM only runs in the child process that `submission.py`
starts: `python record.py <rom> <versus> <seed> <letters> <film>` writes the recording to stdout.
"""

from __future__ import annotations

import struct
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

import numpy as np
from dendrology_battle.cartridge import BLOCK_SIZE
from dendrology_battle.emulator import Emulator
from dendrology_battle.env import CHOOSE, LETTERS, DendrologyBattle

from interfaces import Action, Status

HEIGHT, WIDTH = 160, 240
PICTURE = HEIGHT * WIDTH * 3
BOX_TOP = 112
"""From this row down is the box with the text and the menus. Above it is the scene."""
FOE_BAR = (slice(22, 34), slice(89, 240))
PINE_BAR = (slice(94, 104), slice(43, 87))
FOE_TAB = (slice(37, 53), slice(79, 240))
"""What the game predicts for the move under the cursor: the white end of the foe's bar, and the tab below."""
SMEAR = (slice(37, 53), slice(40, 79))
"""A tab with a long text reaches in here, and the game does not wipe that part away again."""

BLOCK = 8
THUMB = BOX_TOP // BLOCK * (WIDTH // BLOCK) * 3
"""The scene, small: the mean colour of every 8x8 pixels."""
TAIL = 3

HEADER = struct.Struct("<5I")
MAX_FRAMES = 8000
MAX_RUNS = 80
FILM_EVERY = 8
MAX_FILM = 80
FLASH = 4
"""Shorter than this, the text box is still being drawn, or something flies across it."""
MAX_SOUND = 24_000_000

type Policy = Callable[[DendrologyBattle], str | None]


@dataclass(slots=True)
class Run:
    """The text box looked the same for `frames` frames, not counting flashes. `first` is the whole screen as
    that began."""

    first: bytes
    frames: int = 1

    @property
    def box(self) -> bytes:
        return self.first[BOX_TOP * WIDTH * 3 :]


@dataclass(slots=True)
class Step:
    """One button, or one choice for the Ginkgo, and everything until the game waited again."""

    letter: str
    block: bytes = b""
    picture: bytes = b""
    sound: bytes = b""
    scenes: list[bytes] = field(default_factory=list)
    """The scene in every frame, small, without what the game predicts."""
    tail: list[bytes] = field(default_factory=list)
    """The last few different pictures, oldest first. Bars blink while a menu waits."""
    runs: list[Run] = field(default_factory=list)
    film: list[bytes] = field(default_factory=list)
    """Every eighth picture, if anybody wants to watch."""
    filming: bool = False

    def watch(self, emulator: Emulator) -> None:
        picture = emulator.picture()
        scene = np.frombuffer(picture, np.uint8).reshape(HEIGHT, WIDTH, 3)[:BOX_TOP].copy()
        scene[FOE_BAR] = scene[FOE_TAB] = scene[SMEAR] = 0
        rows = scene.reshape(-1, BLOCK, WIDTH * 3).sum(axis=1, dtype=np.uint16)
        blocks = rows.reshape(len(rows), -1, BLOCK, 3).sum(axis=2) // BLOCK**2
        self.scenes.append(blocks.astype(np.uint8).tobytes())
        if not self.tail or self.tail[-1] != picture:
            self.tail = [*self.tail[1 - TAIL :], picture]
        self.sound += emulator.sound()
        if self.filming and len(self.scenes) % FILM_EVERY == 0 and len(self.film) < MAX_FILM:
            self.film.append(picture)
        self._watch_box(picture)

    def _watch_box(self, picture: bytes) -> None:
        box = picture[BOX_TOP * WIDTH * 3 :]
        if self.runs and self.runs[-1].box == box:
            self.runs[-1].frames += 1
            return
        if self.runs and self.runs[-1].frames < FLASH:
            self.runs.pop()
        if self.runs and self.runs[-1].box == box:
            self.runs[-1].frames += 1
        elif len(self.runs) < MAX_RUNS:
            self.runs.append(Run(picture))

    def write(self, out: BinaryIO) -> None:
        out.write(self.letter.encode() or b"-")
        out.write(self.block + self.picture)
        out.write(
            HEADER.pack(len(self.scenes), len(self.runs), len(self.sound), len(self.tail), len(self.film))
        )
        out.write(b"".join(self.scenes) + b"".join(self.tail + self.film))
        for run in self.runs:
            out.write(run.first + struct.pack("<I", run.frames))
        out.write(self.sound)
        out.flush()

    @classmethod
    def read(cls, source: BinaryIO) -> Step | None:
        """None at the end, and when the recording breaks off or makes no sense."""

        def take(size: int) -> bytes:
            data = source.read(size)
            if len(data) != size:
                raise EOFError
            return data

        try:
            letter = take(1).decode("ascii", "replace")
            block, picture = take(BLOCK_SIZE), take(PICTURE)
            frames, runs, sound, tail, film = HEADER.unpack(take(HEADER.size))
            limits = (MAX_FRAMES, MAX_RUNS, MAX_SOUND, TAIL, MAX_FILM)
            if any(
                size > limit for size, limit in zip((frames, runs, sound, tail, film), limits, strict=True)
            ):
                return None
            scenes = [take(THUMB) for _ in range(frames)]
            last = [take(PICTURE) for _ in range(tail)]
            filmed = [take(PICTURE) for _ in range(film)]
            seen = [Run(take(PICTURE), struct.unpack("<I", take(4))[0]) for _ in range(runs)]
            return cls(letter.strip("-"), block, picture, take(sound), scenes, last, seen, filmed)
        except EOFError:
            return None


def play(rom: Path, seed: int, policy: Policy, *, versus: bool, film: bool = False) -> Iterator[Step]:
    """The first step is the opening, before any button."""
    game = DendrologyBattle(rom, versus=versus)
    letter: str | None = ""
    while letter is not None:
        step = Step(letter, filming=film)
        game.on_frame = step.watch
        if not letter:
            game.reset(seed)
        elif letter.isdigit():
            game.step(Action(CHOOSE, 1, {"choice": int(letter)}))
        else:
            game.step(Action(LETTERS[letter]))
        step.block, step.picture = game._cartridge.block(), game.picture()
        yield step
        letter = policy(game) if game.status() is Status.PLAYING else None


def script(letters: str) -> Policy:
    left = iter(letters)
    return lambda game: next(left, None)


def main() -> None:
    rom, versus, seed, letters, film = sys.argv[1:]
    for step in play(Path(rom), int(seed), script(letters), versus=versus == "1", film=film == "1"):
        step.write(sys.stdout.buffer)


if __name__ == "__main__":
    main()
