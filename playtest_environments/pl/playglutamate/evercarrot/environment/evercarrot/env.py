"""Evercarrot as a `GameEnvironment`: bite until nothing lives, faster than it grows back."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from evercarrot.field import ALIVE, ONE, SIZE, SOLID, Net, Numbers, bite, grow, net, one_cell
from interfaces.environment import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

ENVIRONMENT_ID = "playglutamate/evercarrot"
ENVIRONMENT_VERSION = "1.0.0"
TRAINED = Path(__file__).with_name("net.json")
GROWN = 100  # steps from the one cell to the start of the game
MOUTH = 4.5  # the radius of a bite, in cells
CHEW = 5  # steps that pass after every bite
PAUSE = 5  # steps that "wait" lets pass
LONGEST = 200  # the longest wait before a bite
FULL = 30  # bites after which nobody can eat any more
MOVES = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


@cache
def trained() -> Net:
    """The net that this game's trainer found, in whole numbers of 1/4096."""
    return net([whole / ONE for whole in json.loads(TRAINED.read_text(encoding="utf-8"))])


def living(field: Numbers) -> int:
    return int((field[..., SOLID] > ALIVE).sum())


def whole(args: JsonObject, name: str, default: int, most: int) -> int:
    value = args.get(name, default)
    if type(value) is not int or not 0 <= value <= most:
        raise ValueError(f"{name} must be a whole number from 0 to {most}")
    return value


class EvercarrotEnv(GameEnvironment):
    """What happened is kept as a list of waits and bites. The field follows from it."""

    def __init__(self) -> None:
        self.reset()

    def reset(self, seed: int = 0) -> JsonObject:
        self._seed = seed & 0xFFFFFFFF
        self._mouth = (SIZE // 2, SIZE // 2)
        self._past: list[list[int]] = []  # [steps] is a wait, and [column, row] a bite
        self._bites = 0
        self._clock = 0
        self.field = one_cell()
        self._pass(GROWN)
        return self.state()

    def _pass(self, steps: int) -> None:
        for _ in range(steps):
            self.field = grow(self.field, trained(), self._seed, self._clock)
            self._clock += 1

    def _do(self, happened: list[int]) -> None:
        self._past.append(happened)
        if len(happened) == 1:
            self._pass(happened[0])
        else:
            self.field = bite(self.field, *happened, MOUTH)
            self._bites += 1
            if living(self.field):
                self._pass(CHEW)

    def step(self, action: Action) -> StepResult:
        """`bite` may bring `x`, `y` and `wait`, the steps to let pass before it."""
        if action.player != 0:
            raise ValueError(f"no player {action.player}")
        if action.name not in self.action_names():
            raise ValueError(f"unknown action {action.name!r}")
        if action.name == "restart":
            self.reset(self._seed)
            return StepResult(self.state(), self.status(), True)
        x = whole(action.args, "x", self._mouth[0], SIZE - 1)
        y = whole(action.args, "y", self._mouth[1], SIZE - 1)
        wait = whole(action.args, "wait", 0, LONGEST)
        if self.status() is not Status.PLAYING:
            return StepResult(self.state(), self.status(), False, "The meal is over.")
        message = ""
        if action.name == "bite":
            before = living(self.field)
            if wait:
                self._do([wait])
            self._mouth = (x, y)
            self._do([x, y])
            message = f"{before} living cells before, {living(self.field)} now"
        elif action.name == "wait":
            self._do([PAUSE])
        else:
            right, down = MOVES[action.name]
            self._mouth = (
                min(SIZE - 1, max(0, self._mouth[0] + right)),
                min(SIZE - 1, max(0, self._mouth[1] + down)),
            )
        return StepResult(self.state(), self.status(), True, message)

    def state(self) -> JsonObject:
        return {
            "seed": self._seed,
            "mouth": list(self._mouth),
            "past": [list(happened) for happened in self._past],
            "bites": self._bites,
            "steps": self._clock,
            "living": living(self.field),
            "status": self.status().value,
        }

    def load_state(self, state: JsonObject) -> None:
        self.reset(int(state["seed"]))
        for happened in state["past"]:
            self._do([int(number) for number in happened])
        self._mouth = (int(state["mouth"][0]), int(state["mouth"][1]))

    def status(self) -> Status:
        if not living(self.field):
            return Status.WON
        return Status.LOST if self._bites >= FULL else Status.PLAYING

    def action_names(self) -> tuple[str, ...]:
        return (*MOVES, "bite", "wait", "restart")

    def render_png(self) -> bytes:
        from evercarrot.render import render_png

        return render_png(self.field, self._mouth)
