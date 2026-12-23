"""Deeproot as a `GameEnvironment`. For training, drive `engine.Game` directly: it does not copy the state."""

from __future__ import annotations

from deeproot.engine import ACTIONS, TOGETHER_ACTIONS, Game
from interfaces.environment import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

ENVIRONMENT_ID = "playglutamate/deeproot"
ENVIRONMENT_VERSION = "0.1.0"


class DeeprootEnv(GameEnvironment):
    def __init__(self, players: int = 1) -> None:
        self._players = players
        self.game = Game(0, players)

    def reset(self, seed: int = 0) -> JsonObject:
        self.game = Game(seed, self._players)
        return self.state()

    def step(self, action: Action) -> StepResult:
        changed = self.game.step(action.name, action.args, action.player)
        return StepResult(self.state(), self.status(), changed, self.game.message)

    def state(self) -> JsonObject:
        """The seed and every change to its world, so the state stays small and still holds everything."""
        return self.game.to_json()

    def load_state(self, state: JsonObject) -> None:
        self.game = Game.from_json(state)

    def observe(self, player: int = 0) -> JsonObject:
        return self.game.observe(player)

    def status(self) -> Status:
        return Status(self.game.status)

    def action_names(self) -> tuple[str, ...]:
        return TOGETHER_ACTIONS if self._players > 1 else ACTIONS

    def render_png(self) -> bytes:
        from deeproot.render import render_png

        return render_png(self.game)
