"""Level 1 as a `GameEnvironment`: moves, undo and restart."""

from __future__ import annotations

from pathlib import Path

from carrot_count_sheep.engine import DIRECTIONS, Board, load_level, move
from interfaces.environment import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

ENVIRONMENT_ID = "playglutamate/carrot_count_sheep_level_1"
ENVIRONMENT_VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parent.parent
LEVEL_1 = ROOT / "levels" / "level_01.txt"


def board_to_json(board: Board) -> JsonObject:
    status = Status.WON if board.won else Status.LOST if board.lost else Status.PLAYING
    return {
        "grid": list(board.grid),
        "sheep": [[x, y, value] for (x, y), value in sorted(board.sheep.items())],
        "players": [[x, y] for x, y in board.players],
        "countdown": board.countdown,
        "next_needed": board.next_needed,
        "penned": list(board.penned),
        "status": status.value,
    }


def board_from_json(data: JsonObject) -> Board:
    return Board(
        grid=tuple(data["grid"]),
        sheep={(x, y): value for x, y, value in data["sheep"]},
        players=tuple((x, y) for x, y in data["players"]),
        countdown=data["countdown"],
        next_needed=data["next_needed"],
        penned=tuple(data["penned"]),
        won=data["status"] == Status.WON.value,
        lost=data["status"] == Status.LOST.value,
    )


class CarrotCountSheepEnv(GameEnvironment):
    def __init__(self, level: Path = LEVEL_1) -> None:
        self.level = level
        self._start = load_level(level)
        self._board = self._start
        self._history: list[Board] = []
        self._moves = 0

    def reset(self, seed: int = 0) -> JsonObject:
        """The level has no randomness, so the seed is accepted and ignored."""
        self._board, self._history, self._moves = self._start, [], 0
        return self.state()

    def step(self, action: Action) -> StepResult:
        if action.name not in self.action_names():
            raise ValueError(f"unknown action {action.name!r}")
        if not 0 <= action.player < len(self._board.players):
            raise ValueError(f"no player {action.player}")
        before = self._board
        if action.name == "undo":
            if self._history:
                self._board = self._history.pop()
        elif action.name == "restart":
            self._board, self._history = self._start, []
        else:
            self._board = move(before, action.name, action.player)
            if self._board != before:
                self._history.append(before)
        self._moves += 1
        return StepResult(self.state(), self.status(), self._board != before)

    def state(self) -> JsonObject:
        return {
            **board_to_json(self._board),
            "moves": self._moves,
            "undo": [board_to_json(b) for b in self._history],
        }

    def view(self) -> JsonObject:
        """The state without undo history: what replays store and what players see."""
        return {**board_to_json(self._board), "moves": self._moves}

    def load_state(self, state: JsonObject) -> None:
        self._board = board_from_json(state)
        self._history = [board_from_json(b) for b in state.get("undo", [])]
        self._moves = state["moves"]

    def status(self) -> Status:
        return Status(board_to_json(self._board)["status"])

    def action_names(self) -> tuple[str, ...]:
        return (*DIRECTIONS, "undo", "restart")

    def render_png(self) -> bytes:
        from carrot_count_sheep.render import render_png

        return render_png(self.view())
