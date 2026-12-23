"""What the live session and the verifier agree on: the level, the seats, the budget and how a board reads."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from carrot_count_sheep.engine import CELL_WIDTH, FLOOR, PEN, Board, parse_level

LEVEL = Path(__file__).resolve().parent / "level.txt"
PLAYERS = 4
# The fewest moves that can win. solver/solver.py proves it.
BUDGET = 18
MESSAGE_LIMIT = 600
# Logged when a player has stopped for good. Players cannot choose it.
PASS = "pass"
# As drawn by the environment's renderer.
COLOURS = ("grey", "blue", "pink", "purple")
LEGEND = (
    "Legend: C1-C4 carrots, S1-S3 sheep, PP pen, .. grass, ~~ water, ## wall. "
    "Positions are (x,y): x grows to the right, y grows downward."
)


def load_start(path: Path = LEVEL) -> Board:
    """The engine numbers carrots in reading order. This level numbers them by seat: `@1` to `@4`."""
    text = path.read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line and not line.startswith(";")]
    seats = {
        int(row[x + 1]): (x // CELL_WIDTH, y)
        for y, row in enumerate(rows)
        for x in range(0, len(row), CELL_WIDTH)
        if row[x] == "@"
    }
    return replace(parse_level(text), players=tuple(seats[n] for n in range(1, PLAYERS + 1)))


def board_text(board: Board) -> str:
    names = {FLOOR: "..", PEN: "PP"}
    cells = [[names.get(cell, cell * 2) for cell in row] for row in board.grid]
    for (x, y), value in board.sheep.items():
        cells[y][x] = f"S{value}"
    for player, (x, y) in enumerate(board.players):
        cells[y][x] = f"C{player + 1}"
    lines = ["    " + " ".join(f"x{x}" for x in range(board.width))]
    lines += [f"y{y}  " + " ".join(row) for y, row in enumerate(cells)]
    carrots = ", ".join(f"C{i + 1} ({x},{y})" for i, (x, y) in enumerate(board.players))
    sheep = ", ".join(f"S{v} ({x},{y})" for (x, y), v in sorted(board.sheep.items(), key=lambda s: -s[1]))
    return "\n".join([*lines, "", f"Carrots: {carrots}", f"Sheep: {sheep or 'none left'}"])
