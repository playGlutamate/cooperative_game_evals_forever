"""Check the delivered level with the reference engine only."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path

from carrot_count_sheep.engine import DIRECTIONS, Board, Position, move, parse_level
from carrot_count_sheep.env import LEVEL_1, board_to_json
from cases import LETTERS

MAX_WIDTH, MAX_HEIGHT, MAX_MOVES, MAX_POSITIONS = 12, 10, 500, 300_000
MAX_FILE = 20_000

type Cells = list[list[str]]


@dataclass(frozen=True, slots=True)
class Delivered:
    text: str
    board: Board
    solution: list[tuple[str, int]]


def _read(path: Path) -> str:
    if not path.is_file():
        raise ValueError(f"{path.name} is missing")
    if path.stat().st_size > MAX_FILE:
        raise ValueError(f"{path.name} is too big")
    return path.read_bytes().decode("utf-8")


def read_level(folder: Path) -> Delivered:
    """Raises ValueError with the reason when the files break a stated limit."""
    text = _read(folder / "hole_level.txt")
    board = parse_level(text)
    if board.width > MAX_WIDTH or board.height > MAX_HEIGHT:
        raise ValueError(f"the level is {board.width}x{board.height}")
    if len(board.players) != 1 or not board.holes or board.countdown != 3:
        raise ValueError("the level needs one carrot, at least one hole and a countdown of 3")
    letters = "".join(_read(folder / "hole_level_solution.txt").split())
    if not letters or len(letters) > MAX_MOVES or set(letters) - set(LETTERS):
        raise ValueError(f"the solution must be 1 to {MAX_MOVES} of the letters U, D, L and R")
    return Delivered(text, board, [(LETTERS[letter], 0) for letter in letters])


def wins(level: Delivered) -> bool:
    board = level.board
    for name, _ in level.solution:
        board = move(board, name)
    return board.won


def needless_holes(start: Board) -> str:
    """Try everything except pushing a sheep into a hole. Empty when nothing wins."""

    def key(board: Board) -> tuple[Position, frozenset[tuple[Position, int]], int]:
        return board.players[0], frozenset(board.sheep.items()), board.next_needed

    seen, queue = {key(start)}, deque([start])
    while queue:
        board = queue.popleft()
        for direction in DIRECTIONS:
            after = move(board, direction)
            if after is board or after.lost or after.holes != start.holes:
                continue
            if after.won:
                return "the level can be won without using a hole"
            if (place := key(after)) not in seen:
                if len(seen) >= MAX_POSITIONS:
                    return f"the search did not finish within {MAX_POSITIONS} positions"
                seen.add(place)
                queue.append(after)
    return ""


def _cells(board: Board) -> Cells:
    state = board_to_json(board)
    cells = [list(row) for row in state["grid"]]
    for x, y, value in state["sheep"]:
        cells[y][x] = str(value)
    for x, y in state["players"]:
        cells[y][x] = "@"
    return cells


def is_level_1(board: Board) -> bool:
    ours, theirs = _cells(parse_level(LEVEL_1.read_text(encoding="utf-8"))), _cells(board)
    for _ in range(4):
        ours = [list(row) for row in zip(*ours[::-1], strict=True)]
        if theirs in (ours, [row[::-1] for row in ours]):
            return True
    return False
