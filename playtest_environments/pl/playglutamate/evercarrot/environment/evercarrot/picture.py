"""The carrot that is wanted."""

from __future__ import annotations

import numpy as np

from evercarrot.field import SIZE, Numbers

ROWS = (
    "......g...g.....",
    ".....gGg.gGg....",
    "..g..gGg.gG..g..",
    ".gGg..GGgG..gG..",
    "..gGG.gGG.GGg...",
    "....gGGGGGGg....",
    "...oOYOOOOOOr...",
    "..oOYYOOOOOOOr..",
    "..oOYkOOOkOOOr..",
    "..oOOkOOOkOOOr..",
    "..oOpOmOmOpOOr..",
    "...oOOOmOOOOr...",
    "...orOOOOOrrr...",
    "....oOOOOOOr....",
    ".....orrOOr.....",
    "......oOOr......",
    ".......oOr......",
    ".......or.......",
)
COLOURS = {
    "g": 0x7ED957,
    "G": 0x3AA63F,
    "o": 0xF58A2C,
    "O": 0xFF9F3A,
    "Y": 0xFFD07A,
    "r": 0xD9641C,
    "k": 0x2A1A2E,
    "p": 0xFF7F7A,
    "m": 0xB8322F,
}
LEFT, TOP = 4, 3  # where the picture lies in the field


def carrot() -> Numbers:
    """The picture as `colours` gives it: rows, columns, and red, green, blue, solid from 0 to 1."""
    wanted = np.zeros((SIZE, SIZE, 4))
    for y, row in enumerate(ROWS, TOP):
        for x, letter in enumerate(row, LEFT):
            if letter in COLOURS:
                colour = COLOURS[letter]
                wanted[y, x] = [(colour >> 16) / 255, (colour >> 8 & 255) / 255, (colour & 255) / 255, 1]
    return wanted


def error(shown: Numbers) -> float:
    """How far a field's colours are from the picture: the mean square. 0 is the picture itself."""
    return float(np.mean((shown - carrot()) ** 2))
