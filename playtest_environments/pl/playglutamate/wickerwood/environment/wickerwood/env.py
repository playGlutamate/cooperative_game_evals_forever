"""Wickerwood as a `GameEnvironment`. For fast play, drive `engine.Game` directly."""

from __future__ import annotations

from interfaces import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject
from wickerwood.engine import Game
from wickerwood.text import describe

ENVIRONMENT_ID = "playglutamate/wickerwood"
ENVIRONMENT_VERSION = "0.1.0"
PICK = "pick"


class Wickerwood(GameEnvironment):
    """The one action is `pick`, with the `number` of an option from the list that `describe()` ends with."""

    def __init__(self) -> None:
        self.game = Game(0)

    def reset(self, seed: int = 0) -> JsonObject:
        self.game = Game(seed)
        return self.state()

    def step(self, action: Action) -> StepResult:
        if action.name != PICK:
            raise ValueError(f"unknown action {action.name!r}")
        number, options = action.args.get("number"), self.game.options()
        if type(number) is not int or not 1 <= number <= len(options):
            message = f"There is no option {number!r}." if options else "The run is over."
            return StepResult(self.state(), self.status(), changed=False, message=message)
        self.game.pick(options[number - 1])
        return StepResult(self.state(), self.status(), changed=True)

    def describe(self) -> str:
        """All that a player may see. `state()` also holds what is hidden, such as the order of the cards."""
        return describe(self.game)

    def state(self) -> JsonObject:
        return self.game.to_json()

    def load_state(self, state: JsonObject) -> None:
        self.game = Game.from_json(state)

    def status(self) -> Status:
        return Status(self.game.phase) if self.game.phase in ("won", "lost") else Status.PLAYING

    def action_names(self) -> tuple[str, ...]:
        return (PICK,)

    def render_png(self) -> bytes:
        # Imported here, so that containers can play without Pillow.
        from wickerwood.render import render_png

        return render_png(self.describe())
