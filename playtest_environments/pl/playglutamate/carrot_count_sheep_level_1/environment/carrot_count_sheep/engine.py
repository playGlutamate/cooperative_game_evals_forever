"""Rules of Carrot Count Sheep, as used by level 1. Pure logic: no display, clock or randomness."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

WALL, FLOOR, PEN, WATER = "#", ".", "P", "~"
SOLID = frozenset({WALL, WATER})
CELL_WIDTH = 2
TERRAIN = {"##": WALL, "..": FLOOR, "P.": PEN, "~~": WATER}
DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

type Position = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Board:
    """Everything that can change, plus the fixed terrain. Moves return a new board."""

    grid: tuple[str, ...]
    sheep: dict[Position, int]
    players: tuple[Position, ...]
    countdown: int
    next_needed: int
    penned: tuple[int, ...] = ()
    won: bool = False
    lost: bool = False

    @property
    def width(self) -> int:
        return len(self.grid[0])

    @property
    def height(self) -> int:
        return len(self.grid)

    def terrain(self, pos: Position) -> str:
        x, y = pos
        return self.grid[y][x] if 0 <= x < self.width and 0 <= y < self.height else WALL


def parse_level(text: str) -> Board:
    """Read the game's text format: two characters per cell, `;` lines hold settings."""
    countdown = 3
    rows: list[str] = []
    for line in text.splitlines():
        if line.startswith(";"):
            key, _, value = line.lstrip("; ").partition("=")
            if key.strip() == "countdown":
                countdown = int(value)
        elif line:
            rows.append(line)
    if not rows or any(len(r) != len(rows[0]) or len(r) % CELL_WIDTH for r in rows):
        raise ValueError("a level needs equal-length rows of two characters per cell")
    grid: list[str] = []
    sheep: dict[Position, int] = {}
    players: list[Position] = []
    for y, row in enumerate(rows):
        cells = ""
        for x in range(len(row) // CELL_WIDTH):
            code = row[x * CELL_WIDTH : (x + 1) * CELL_WIDTH]
            if code in TERRAIN:
                cells += TERRAIN[code]
                continue
            cells += FLOOR
            if code[0] == "@":
                players.append((x, y))
            elif code[0] == "s" and code[1].isdigit() and code[1] != "0":
                sheep[(x, y)] = int(code[1])
            else:
                raise ValueError(f"unknown cell code {code!r} at {(x, y)}")
        grid.append(cells)
    if not players:
        raise ValueError("a level needs a player start")
    return Board(tuple(grid), sheep, tuple(players), countdown, countdown)


def load_level(path: Path) -> Board:
    return parse_level(path.read_text(encoding="utf-8"))


def move(board: Board, direction: str, player: int = 0) -> Board:
    """Move one carrot a single tile. Returns the same board object when nothing changes."""
    if board.won or board.lost:
        return board
    dx, dy = DIRECTIONS[direction]
    px, py = board.players[player]
    target = (px + dx, py + dy)
    if board.terrain(target) in SOLID or target in board.players:
        return board
    if target in board.sheep:
        pushed = _push(board, target, dx, dy)
        if pushed is None:
            return board
        board = pushed
    if board.terrain(target) == PEN:
        if board.next_needed != 0:
            return board
        return replace(_walk(board, player, target), won=True)
    return _walk(board, player, target)


def _walk(board: Board, player: int, target: Position) -> Board:
    players = (*board.players[:player], target, *board.players[player + 1 :])
    return replace(board, players=players)


def _push(board: Board, start: Position, dx: int, dy: int) -> Board | None:
    """Push the line of sheep that begins at `start`. None means it would not budge."""
    chain: list[Position] = []
    x, y = start
    while (x, y) in board.sheep:
        chain.append((x, y))
        x, y = x + dx, y + dy
    front = (x, y)
    sheep = dict(board.sheep)
    # Other carrots are as solid as walls.
    if board.terrain(front) in SOLID or front in board.players:
        if len(chain) < 2:
            return None
        sheep[chain[-1]] += sheep.pop(chain[-2])
        _shift(sheep, chain[:-2], dx, dy)
        return replace(board, sheep=sheep)
    value = sheep.pop(chain[-1])
    if board.terrain(front) == PEN and value == board.next_needed:
        board = replace(board, penned=(*board.penned, value), next_needed=board.next_needed - 1)
    else:
        sheep[front] = value
        if board.terrain(front) == PEN:
            board = replace(board, lost=True)
    _shift(sheep, chain[:-1], dx, dy)
    return replace(board, sheep=sheep)


def _shift(sheep: dict[Position, int], chain: list[Position], dx: int, dy: int) -> None:
    for x, y in reversed(chain):
        sheep[(x + dx, y + dy)] = sheep.pop((x, y))
