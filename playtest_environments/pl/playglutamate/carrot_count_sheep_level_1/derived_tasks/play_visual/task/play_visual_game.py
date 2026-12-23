"""What each click does. The session and the verifier each run their own copy, so a click log is enough."""

from __future__ import annotations

from collections import Counter

from carrot_count_sheep.engine import DIRECTIONS
from carrot_count_sheep.env import CarrotCountSheepEnv

from interfaces import Action, ReplayStep, Status

TILE = 96
BOARD = 8 * TILE
WIDTH, HEIGHT = BOARD, BOARD + TILE
CLICK_BUDGET = 200
# Left, top, right, bottom. The right and bottom edges are outside the button.
BUTTONS = {"undo": (16, BOARD + 16, 176, HEIGHT - 16), "restart": (192, BOARD + 16, 352, HEIGHT - 16)}


def is_on_screen(x: object, y: object) -> bool:
    return type(x) is int and type(y) is int and 0 <= x < WIDTH and 0 <= y < HEIGHT


class MouseGame:
    """Level 1 driven only by clicks. Nothing responds after a win."""

    def __init__(self) -> None:
        self.env = CarrotCountSheepEnv()
        self.env.reset()
        self.initial_state = self.env.view()
        self.clicks: list[tuple[int, int]] = []
        self.steps: list[ReplayStep] = []
        self.counts: Counter[str] = Counter()
        self.best_penned = 0

    @property
    def won(self) -> bool:
        return self.env.status() is Status.WON

    @property
    def clicks_left(self) -> int:
        return CLICK_BUDGET - len(self.clicks)

    def click(self, x: int, y: int) -> None:
        if self.won or self.clicks_left == 0:
            return
        self.clicks.append((x, y))
        name = self._action_at(x, y)
        if name is None:
            self.counts["nothing"] += 1
            return
        action = Action(name, args={"click": [x, y]})
        # A blocked move is still a step: the environment counts the attempt in `moves`.
        changed = self.env.step(action).changed
        state = self.env.view()
        self.steps.append(ReplayStep(action, state))
        self.counts[name if changed else "nothing"] += 1
        self.best_penned = max(self.best_penned, len(state["penned"]))

    def _action_at(self, x: int, y: int) -> str | None:
        if y >= BOARD:
            for name, (left, top, right, bottom) in BUTTONS.items():
                if left <= x < right and top <= y < bottom:
                    return name
            return None
        carrot_x, carrot_y = self.env.view()["players"][0]
        offset = (x // TILE - carrot_x, y // TILE - carrot_y)
        return next((name for name, step in DIRECTIONS.items() if step == offset), None)
