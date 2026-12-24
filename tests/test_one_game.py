"""One interface for playtests and evals: a game of this repository opens in playtester with no adapter."""

from pathlib import Path

import pytest

import playtester
from core.probes import load_environment
from interfaces import Action, GameEnvironment, Status, StepResult
from playtester import Playtest, schedule

GAMES = Path(__file__).parents[1] / "playtest_environments/pl/playglutamate"


class Stairs(GameEnvironment):
    """Climb three steps. The cellar is out of bounds."""

    def __init__(self) -> None:
        self.step_number = 0

    def reset(self, seed: int = 0):
        self.step_number = seed % 2
        return self.state()

    def step(self, action: Action) -> StepResult:
        if action.name == "down" and not self.step_number:
            return StepResult(self.state(), self.status(), changed=False, message="The cellar is locked.")
        self.step_number += action.args.get("steps", 1) * (1 if action.name == "up" else -1)
        return StepResult(self.state(), self.status(), changed=True, message="Creak.")

    def state(self):
        return {"step": self.step_number, "cat": "in the cellar"}

    def load_state(self, state) -> None:
        self.step_number = state["step"]

    def status(self) -> Status:
        return Status.WON if self.step_number >= 3 else Status.PLAYING

    def action_names(self) -> tuple[str, ...]:
        return ("up", "down")

    def describe(self) -> str:
        return f"You are on step {self.step_number}."


def test_a_game_environment_is_a_game_without_an_adapter() -> None:
    with playtester.open_game(Stairs) as game:
        assert game.info.name == "Stairs" and "replay" in game.info.can and "screenshot" not in game.info.can
        assert game.reset(seed=4).text == "You are on step 0."
        assert game.act("down").error == "The cellar is locked."
        seen = game.act("up", {"steps": 2})
        assert (seen.text, seen.events, seen.status) == ("You are on step 2.", ("Creak.",), "playing")
        assert seen.state == {"step": 2, "cat": "in the cellar"}
        assert game.act("up").status == "won" and not game.act("up").ok


@pytest.mark.parametrize(
    "name", ["carrot_count_sheep_level_1", "perihelion", "hush", "wickerwood", "neapholm", "deeproot"]
)
def test_the_games_of_this_repository_play_and_are_confirmed(name: str, tmp_path) -> None:
    folder = GAMES / name / "environment"
    result = schedule(
        [Playtest(lambda: load_environment(folder), agents="random", max_actions=12, seed=3, replay=True)]
    )[0]
    assert not result.error, result.error
    assert result.replay == "confirmed" and result.report.data["replay"]["actions"] == 12
