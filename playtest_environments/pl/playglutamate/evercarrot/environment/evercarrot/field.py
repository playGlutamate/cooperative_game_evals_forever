"""The field: 24 x 24 cells that all follow the same small net. A carrot is what comes of it.

A cell is 12 numbers: red, green, blue, how solid it is, and eight that nobody sees. In every step a cell
feels itself and its eight neighbours, and the net says how its numbers change. No cell knows where it is.

Everything is counted in whole numbers of 1/4096, which floats hold exactly. So the same net and the same
chance give the same carrot on every machine, and in the browser, where `web/field.js` does the same.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import numpy.typing as npt

type Numbers = npt.NDArray[np.float64]
type Net = tuple[Numbers, Numbers, Numbers]

SIZE = 24  # cells across and down. The field has no edge: left meets right, and top meets bottom
CHANNELS = 12
HIDDEN = 64
SHAPES = ((3 * CHANNELS, HIDDEN), (HIDDEN,), (HIDDEN, CHANNELS))  # of the net's three parts
NUMBERS = 3 * CHANNELS * HIDDEN + HIDDEN + HIDDEN * CHANNELS  # 3,136 in all
ONE = 4096  # what counts as 1
LIMIT = 8 * ONE  # no number in a cell or in the net is larger than 8
SOLID = 3  # the channel that says how solid a cell is
ALIVE = 410  # a cell lives if it or a neighbour is more solid than this, about 0.1
MIDDLE = SIZE // 2


def net(numbers: Sequence[float] | Numbers) -> Net:
    """The three parts of the net from one list, rounded to 1/4096 and kept between -8 and 8."""
    flat = np.asarray(numbers, dtype=np.float64).reshape(NUMBERS)
    whole = np.clip(np.floor(flat * ONE + 0.5), -LIMIT, LIMIT)
    ends = np.cumsum([int(np.prod(shape)) for shape in SHAPES])
    feel, bias, change = (
        part.reshape(shape) for part, shape in zip(np.split(whole, ends[:-1]), SHAPES, strict=True)
    )
    return feel, bias, change


def one_cell() -> Numbers:
    """An empty field with a single living cell in the middle."""
    field = np.zeros((SIZE, SIZE, CHANNELS))
    field[MIDDLE, MIDDLE, SOLID:] = ONE
    return field


def beside(field: Numbers, down: int, right: int) -> Numbers:
    """What each cell finds that many rows down and columns to the right."""
    return np.roll(field, (-down, -right), (0, 1))


def alive(field: Numbers) -> npt.NDArray[np.bool_]:
    solid = field[..., SOLID] > ALIVE
    near = np.zeros_like(solid)
    for down in (-1, 0, 1):
        for right in (-1, 0, 1):
            near |= np.roll(solid, (down, right), (0, 1))
    return near


def chance(seed: int, step: int) -> npt.NDArray[np.bool_]:
    """Which cells act in this step: about half of them, by a hash of the seed, the step and the cell."""
    cells = np.arange(SIZE * SIZE, dtype=np.uint32)
    start = np.uint32((seed ^ step * 0x9E3779B1) & 0xFFFFFFFF)
    mixed = start ^ cells * np.uint32(0x85EBCA77)
    for factor in (0x2C1B3C6D, 0x297A2D39):
        mixed = (mixed ^ mixed >> np.uint32(15)) * np.uint32(factor)
    return ((mixed ^ mixed >> np.uint32(15)) & np.uint32(1)).astype(bool).reshape(SIZE, SIZE)


def senses(field: Numbers) -> Numbers:
    """A cell's own numbers, how they grow to the right and how they grow downward, all times eight."""
    across = beside(field, 0, 1) - beside(field, 0, -1)
    downward = beside(field, 1, 0) - beside(field, -1, 0)
    return np.concatenate(
        [
            8 * field,
            2 * across + beside(across, 1, 0) + beside(across, -1, 0),
            2 * downward + beside(downward, 0, 1) + beside(downward, 0, -1),
        ],
        axis=-1,
    )


def grow(field: Numbers, rule: Net, seed: int, step: int) -> Numbers:
    """The field one step later. Only living cells act, and a cell with nothing alive around it is emptied."""
    feel, bias, change = rule
    hidden = np.maximum(0, np.floor((senses(field) @ feel) / (8 * ONE)) + bias)
    lives = alive(field)[..., None]
    moved = np.floor((hidden @ change) / ONE) * (lives & chance(seed, step)[..., None])
    after = np.clip(field + moved, -LIMIT, LIMIT)
    return after * (lives & alive(after)[..., None])


def bite(field: Numbers, x: int, y: int, radius: float) -> Numbers:
    """The field without the cells around column `x` and row `y`. A bite does not reach around the edge."""
    rows, columns = np.mgrid[:SIZE, :SIZE]
    left = field.copy()
    left[(rows - y) ** 2 + (columns - x) ** 2 <= radius * radius] = 0
    return left


def colours(field: Numbers) -> Numbers:
    """Red, green, blue and solid of every cell, from 0 to 1. The colours are already multiplied by solid."""
    return np.clip(field[..., :4] / ONE, 0, 1)
