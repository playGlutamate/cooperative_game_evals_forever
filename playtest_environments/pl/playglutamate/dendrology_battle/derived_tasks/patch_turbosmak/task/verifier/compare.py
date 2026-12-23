"""Is a battle on the submitted ROM the same as on ours, and did TURBOSMAK do its work?"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
from dendrology_battle import view
from dendrology_battle.view import Phase
from record import BOX_TOP, FLASH, FOE_BAR, FOE_TAB, HEIGHT, PINE_BAR, SMEAR, WIDTH, Run, Step
from sound import closest

type Same = Callable[[Run, Run], bool]

NAME = (slice(121, 137), slice(0, 90))
"""Where the menu of moves has the pine's basic move."""

RESULT, VIGOR = 0x07, 2
PINE, GINKGO = 0x20, 0x90
FIRST_SLOT = PINE + 8
LAST_MOVE = 0x0E
FOE_LOSS = slice(0x100, 0x102)

# A patch may cost a little time, and then a picture comes a frame sooner or later.
LATE_FRAMES = 3
EMPTY_BAR = (slice(22, 34), slice(129, 240))
"""The foe's bar without its drops of sap: roots may drink one from the blow that fells it."""
SCENE_AVERAGE, SCENE_WORST = 0.8, 2.5
"""How far the scene may be from ours, in levels of 255 for each 8x8 block. A slip of one frame gives 0.3
and 0.7, another animation at least 1.9 and 5.2."""
STANDS = 8
"""A text that stands for 8 frames in one recording must be there for `FLASH` in the other."""
SOUND_AVERAGE, SOUND_WORST = 0.07, 0.4
"""See `sound.py`. Our patch gives at most 0.01 and 0.05, one that costs some frames 0.05 and 0.31, and one
missing sound effect at least 0.02 and 0.5."""


def pixels(picture: bytes) -> np.ndarray[tuple[int, ...], np.dtype[np.uint8]]:
    return np.frombuffer(picture, np.uint8).reshape(HEIGHT, WIDTH, 3).copy()


def cut(picture: bytes, area: tuple[slice, slice]) -> bytes:
    return pixels(picture)[area].tobytes()


def without(picture: bytes, *areas: tuple[slice, slice]) -> bytes:
    left = pixels(picture)
    for area in areas:
        left[area] = 0
    return left.tobytes()


def in_move_menu(step: Step) -> bool:
    """SELECT shows a page about the move in place of the menu."""
    return view.phase(step.block) == Phase.MOVES and step.letter != "S"


def on_basic_move(step: Step) -> bool:
    return in_move_menu(step) and step.block[0x0D] == 0


@dataclass(frozen=True, slots=True)
class Names:
    """How a ROM writes the pine's basic move in the menu: with the cursor on it, and without."""

    chosen: bytes
    other: bytes

    @classmethod
    def of(cls, menus: Sequence[Step]) -> Names:
        """From the steps of the buttons A and DOWN in the first turn."""
        return cls(cut(menus[1].picture, NAME), cut(menus[2].picture, NAME))

    def shown_in(self, picture: bytes) -> bool:
        return cut(picture, NAME) in (self.chosen, self.other)


@dataclass(frozen=True, slots=True)
class Comparer:
    ours: tuple[Names, ...]
    """The original's names and ours. A picture of ours with one of them is a menu."""

    def difference(self, expected: Sequence[Step], seen: Sequence[Step]) -> str:
        """What is different, in words, or nothing. The name in the menu is judged elsewhere."""
        for number, step in enumerate(expected):
            if number >= len(seen):
                return f"it broke off after {number} of {len(expected)} steps"
            if problem := self._step(step, seen[number]):
                return f"step {number} ({step.letter or 'the opening'}): {problem}"
        return "" if len(seen) == len(expected) else "it goes on after the end"

    def _step(self, expected: Step, seen: Step) -> str:
        if problem := self.state(expected, seen):
            return problem
        if not self._same_screen(expected, seen):
            return "the screen is different"
        if not seen.scenes or abs(len(expected.scenes) - len(seen.scenes)) > LATE_FRAMES:
            return f"it took {len(seen.scenes)} frames instead of {len(expected.scenes)}"
        apart = scenes_apart(expected.scenes, seen.scenes)
        if apart.mean() > SCENE_AVERAGE or np.quantile(apart, 0.95) > SCENE_WORST:
            return "the animation is different"
        if not self.same_texts(expected.runs, seen.runs):
            return "the text is different"
        return ""

    @staticmethod
    def state(expected: Step, seen: Step) -> str:
        """Compares the game's own numbers. Which number the pine's first move has is left open."""
        a, b = bytearray(expected.block), bytearray(seen.block)
        for block in (a, b):
            block[FIRST_SLOT] = 0
            if on_basic_move(expected):
                block[FOE_LOSS] = b"\0\0"
        wrong = [at for at, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
        for side, name in ((GINKGO, "the Ginkgo"), (PINE, "the pine")):
            if side + VIGOR in wrong or side + VIGOR + 1 in wrong:
                return f"{name} has {vigor(seen, side)} Vigor instead of {vigor(expected, side)}"
        return "the state of the battle is different" if wrong else ""

    def _same_screen(self, expected: Step, seen: Step) -> bool:
        areas = [SMEAR]
        if in_move_menu(expected):
            areas.append(NAME)
        if on_basic_move(expected):
            areas += [FOE_BAR, FOE_TAB]
        if (
            expected.letter == "S"
        ):  # the page about a move keeps the bars as they were, in the middle of a blink
            areas += [FOE_BAR, PINE_BAR]
        ours = [without(picture, *areas) for picture in expected.tail]
        theirs = [without(picture, *areas) for picture in seen.tail]
        # The bars blink while a menu waits. A frame's slip may show one recording the picture before.
        return bool(theirs) and (ours[-1] in theirs or theirs[-1] in ours)

    def same_text(self, a: Run, b: Run) -> bool:
        if a.box == b.box:
            return True
        menu = any(names.shown_in(run.first) for names in self.ours for run in (a, b))
        return (
            menu
            and without(a.first, NAME)[BOX_TOP * WIDTH * 3 :] == without(b.first, NAME)[BOX_TOP * WIDTH * 3 :]
        )

    def same_texts(self, a: Sequence[Run], b: Sequence[Run]) -> bool:
        return in_order(a, b, self.same_text) and in_order(b, a, self.same_text)


def scenes_apart(
    expected: Sequence[bytes], seen: Sequence[bytes]
) -> np.ndarray[tuple[int], np.dtype[np.float64]]:
    """For each of our frames, how far away the closest of theirs is that came at about that time."""
    a, b = (
        np.frombuffer(b"".join(s), np.uint8).reshape(len(s), -1).astype(np.int16) for s in (expected, seen)
    )
    at = np.arange(len(a))
    shifts = range(-LATE_FRAMES, LATE_FRAMES + 1)
    return np.min([np.abs(a - b[np.clip(at + s, 0, len(b) - 1)]).mean(axis=1) for s in shifts], axis=0)


def in_order(some: Sequence[Run], every: Sequence[Run], same: Same) -> bool:
    """Everything that stands in `some` is in `every` too, in the same order."""
    rest = iter([run for run in every if run.frames >= FLASH])
    return all(any(same(run, other) for other in rest) for run in some if run.frames >= STANDS)


def new_text(before: Step, after: Step) -> Run:
    known = [run.box for run in before.runs]
    return next(run for run in after.runs if run.frames >= STANDS and run.box not in known)


def vigor(step: Step, side: int) -> int:
    return int.from_bytes(step.block[side + VIGOR : side + VIGOR + 2], "little")


def sound_difference(expected: Sequence[Step], seen: Sequence[Step]) -> str:
    # Step by step, so that a frame more or less does not shift the rest.
    stream, start, found = b"".join(step.sound for step in seen), 0, []
    for ours, theirs in zip(expected, seen, strict=False):
        found.append(closest(ours.sound, stream, start, LATE_FRAMES))
        start += len(theirs.sound)
    windows = np.concatenate(found) if found else np.zeros(0)
    if not len(windows):
        return "nothing to hear"
    average, worst = float(windows.mean()), float(np.quantile(windows, 0.99))
    if average > SOUND_AVERAGE or worst > SOUND_WORST:
        return f"the sound is different ({average:.0%} on average, {worst:.0%} at the worst moments)"
    return ""


@dataclass(frozen=True, slots=True)
class KnockOut:
    """The last step of our own battle. Its last texts: `used`, maybe a remark on the hit, wilted, result."""

    expected: Step
    used: Run
    comparer: Comparer

    def problem(self, seen: Step) -> str:
        if seen.block[RESULT] != 0 or not view.is_over(seen.block):
            return f"the pine did not win: the Ginkgo has {vigor(seen, GINKGO)} Vigor left"
        if vigor(seen, GINKGO):
            return "the pine won, but the Ginkgo has Vigor left"
        if vigor(seen, PINE) != vigor(self.expected, PINE):
            return f"the pine has {vigor(seen, PINE)} Vigor instead of {vigor(self.expected, PINE)}"
        if without(seen.picture, SMEAR) != without(self.expected.picture, SMEAR):
            return "the last screen is not the pine's victory"
        ours = [run for run in self.expected.runs if run.frames >= STANDS]
        texts = [run for run in seen.runs if run.frames >= STANDS]
        at = next(n for n, run in enumerate(ours) if run.box == self.used.box)
        if len(texts) < at + 3 or not all(
            self.comparer.same_text(a, b) for a, b in zip(ours[:at], texts[:at], strict=True)
        ):
            return "what happens before the move is different"
        *between, wilted, result = texts[at + 1 :]
        if (wilted.box, result.box) != (ours[-2].box, ours[-1].box):
            return "the Ginkgo does not wilt after the move"
        if len(between) > 1:
            return "too much happens between the move and the fall"
        if cut(wilted.first, EMPTY_BAR) != cut(ours[-2].first, EMPTY_BAR):
            return "the Ginkgo's bar is not empty when it wilts"
        return ""

    def named(self, seen: Step) -> bool:
        return any(run.box == self.used.box and run.frames >= STANDS for run in seen.runs)
