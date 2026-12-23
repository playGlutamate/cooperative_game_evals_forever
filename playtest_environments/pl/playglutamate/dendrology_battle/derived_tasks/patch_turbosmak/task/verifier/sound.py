"""Compare what two recordings sound like: how loud each of 16 bands of pitch is, eight times a second.

Samples cannot be compared one by one. The console's tone channels run freely, so a patch that takes a few
machine cycles more shifts their waves by a hair, which nobody can hear.
"""

from __future__ import annotations

from itertools import pairwise

import numpy as np
from dendrology_battle.emulator import SOUND_RATE

type Levels = np.ndarray[tuple[int, ...], np.dtype[np.float64]]

WINDOW = SOUND_RATE // 8
FRAME = SOUND_RATE * 280_896 // 2**24 * 4
"""Bytes of sound in one picture's time: 280,896 cycles of a 2^24 Hz clock, two channels of two bytes."""
EDGES = (np.geomspace(60, 12_000, 17) * WINDOW / SOUND_RATE).astype(int)
SILENCE = 4096.0
"""Keeps a hiss that is next to nothing from counting as a difference."""


def levels(sound: bytes) -> Levels:
    mono = np.frombuffer(sound[: len(sound) // 4 * 4], "<i2").reshape(-1, 2).mean(axis=1)
    windows = mono[: len(mono) // WINDOW * WINDOW].reshape(-1, WINDOW)
    windows = (windows - windows.mean(axis=1, keepdims=True)) * np.hanning(WINDOW)
    power = np.abs(np.fft.rfft(windows)) ** 2
    bands = [power[:, low : max(low + 1, high)].sum(axis=1) for low, high in pairwise(EDGES)]
    return np.sqrt(np.stack(bands, axis=1))


def differences(expected: bytes, heard: bytes) -> Levels:
    """For each window, 0 if they sound the same and 1 if they have nothing in common."""
    a, b = levels(expected), levels(heard)
    count = min(len(a), len(b))
    a, b = a[:count], b[:count]
    found: Levels = np.abs(a - b).sum(axis=1) / (a.sum(axis=1) + b.sum(axis=1) + SILENCE)
    return found


def closest(expected: bytes, stream: bytes, start: int, slack: int) -> Levels:
    """The differences where `expected` fits `stream` best, up to `slack` frames before or after `start`."""
    starts = [max(0, start + frames * FRAME) for frames in range(-slack, slack + 1)]
    found = [differences(expected, stream[at : at + len(expected)]) for at in starts]
    longest = max(map(len, found))
    return min((f for f in found if len(f) == longest), key=lambda f: float(f.mean()) if len(f) else 0.0)
