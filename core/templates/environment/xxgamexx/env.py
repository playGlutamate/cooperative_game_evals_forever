"""Step on the numbered stones in order. The same seed and actions always give the same game."""

from __future__ import annotations

import random

from interfaces import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

WIDTH, HEIGHT, STONES = 7, 5, 3
START = (3, 2)
DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


class XxClassxX(GameEnvironment):
    def __init__(self) -> None:
        self.reset()

    def reset(self, seed: int = 0) -> JsonObject:
        cells = [(x, y) for y in range(HEIGHT) for x in range(WIDTH) if (x, y) != START]
        # Its own generator, so that nothing else can change which stones a seed gives.
        self._stones = random.Random(seed).sample(cells, STONES)
        self._player = START
        self._found = 0
        self._moves = 0
        return self.state()

    def step(self, action: Action) -> StepResult:
        if action.name not in DIRECTIONS:
            raise ValueError(f"unknown action {action.name!r}")
        before, found = self._player, self._found
        if self.status() is Status.PLAYING:
            dx, dy = DIRECTIONS[action.name]
            x, y = before[0] + dx, before[1] + dy
            if 0 <= x < WIDTH and 0 <= y < HEIGHT:
                self._player = (x, y)
            self._moves += 1
            if self._player == self._stones[self._found]:
                self._found += 1
        message = f"You found stone {self._found}." if self._found > found else ""
        return StepResult(self.state(), self.status(), self._player != before, message)

    def state(self) -> JsonObject:
        return {
            "player": list(self._player),
            "stones": [list(stone) for stone in self._stones],
            "found": self._found,
            "moves": self._moves,
        }

    def load_state(self, state: JsonObject) -> None:
        self._player = (state["player"][0], state["player"][1])
        self._stones = [(x, y) for x, y in state["stones"]]
        self._found = state["found"]
        self._moves = state["moves"]

    def status(self) -> Status:
        return Status.WON if self._found == STONES else Status.PLAYING

    def action_names(self) -> tuple[str, ...]:
        return tuple(DIRECTIONS)

    def render_png(self) -> bytes:
        # Imported here, because the containers have nothing to draw with. core/brush.py explains it:
        # box, circle, oval, polygon, text and glow. Glow first, and then draw what shines on top.
        from core.brush import Board

        board = Board(WIDTH, HEIGHT, "#16233f")
        for x, y in ((x, y) for y in range(HEIGHT) for x in range(WIDTH) if (x + y) % 2):
            board.box(x, y, 1, 1, "#1b2b4d")
        for number, (x, y) in enumerate(self._stones, 1):
            is_next, is_found = number == self._found + 1, number <= self._found
            if is_next:
                board.glow(x, y, 1.3, "#ffc861")
            board.oval(x, y + 0.12, 0.86, 0.72, "#0a1226")
            board.oval(x, y, 0.86, 0.72, "#33456f" if is_found else "#ffe3a6" if is_next else "#a9b8d8")
            board.text(x, y - 0.01, str(number), 0.42, "#5c70a0" if is_found else "#16233f")
        x, y = self._player
        board.oval(x, y + 0.34, 0.5, 0.16, "#00000070")
        board.circle(x, y, 0.3, "#ff7a59")
        for side in (-0.11, 0.11):
            board.circle(x + side, y - 0.05, 0.075, "#ffffff")
            board.circle(x + side, y - 0.04, 0.038, "#16233f")
        return board.png()
