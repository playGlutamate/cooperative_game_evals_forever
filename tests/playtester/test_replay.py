"""One game for playtests and evals, and the rule `replay`: the same actions again, and the same game."""

import itertools
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import playtester
from core.probes import load_environment
from interfaces import Action, GameEnvironment, Status, StepResult
from playtester import Playtest, schedule
from playtester.agents.interface import UsageError
from playtester.settings import read_settings

REPO = Path(__file__).parents[2]
GAMES = REPO / "playtest_environments/pl/playglutamate"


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


def test_a_game_without_the_promise_stops_before_the_start(tmp_path) -> None:
    class Lamp:
        def switch(self) -> str:
            return "Click."

    with pytest.raises(UsageError, match="does not promise that the same actions give the same game"):
        playtester.run("random", game=Lamp, replay=True, out=tmp_path / "out")
    assert not (tmp_path / "out").exists()
    report = playtester.run("random", game=Lamp, max_actions=2, out=tmp_path / "out")
    assert report.replay == "" and report.data["replay"] is None


def moody(when: int, field: str):
    """Promises to be the same again, and is another game in every new copy, from action `when` on."""
    copies = itertools.count()

    class Moody:
        replay = True
        actions = ({"name": "go"},)

        def __init__(self) -> None:
            self.mood, self.steps = next(copies), 0

        def reset(self) -> None:
            self.steps = 0

        def act(self, name, arguments) -> None:
            self.steps += 1

        def observe(self):
            odd = {field: f"mood {self.mood}"} if self.steps >= when else {}
            return {"text": f"step {self.steps}", **odd}

        def state(self):
            return {}

    return Moody


@pytest.mark.parametrize(
    ("when", "field", "found"),
    [
        (3, "text", "differs at action 3: text"),
        (0, "text", "differs at the start: text"),
        (9, "text", "confirmed"),
    ],
)
def test_the_first_difference_is_named(tmp_path, when: int, field: str, found: str) -> None:
    report = playtester.run("random", game=moody(when, field), max_actions=5, replay=True, out=tmp_path)
    assert report.replay == found
    assert f"**Replay {found}" in (tmp_path / "report.md").read_text().replace("\\", "")


class Fall:
    """Crashes at the third step, always."""

    replay = True
    actions = ({"name": "go"},)

    def __init__(self) -> None:
        self.steps = 0

    def reset(self) -> None:
        self.steps = 0

    def act(self, name, arguments) -> None:
        self.steps += 1

    def observe(self) -> str:
        if self.steps == 3:
            raise RuntimeError("the floor is gone")
        return f"step {self.steps}"


def test_the_same_crash_again_is_the_same_game(tmp_path) -> None:
    report = playtester.run("random", game=Fall, max_actions=5, replay=True, out=tmp_path)
    assert report.crashed and report.replay == "confirmed"
    # the tries to repeat the crash are not counted as play
    assert report.data["replay"]["actions"] == report.actions


def test_a_fresh_game_that_does_not_start_is_said(tmp_path) -> None:
    starts = itertools.count()

    class Once(Fall):
        def __init__(self) -> None:
            if next(starts):
                raise OSError("the disk is gone")
            super().__init__()

    report = playtester.run("random", game=Once, max_actions=2, replay=True, out=tmp_path)
    assert report.replay.startswith("not checked: the game did not start again")


class Rope:
    """Pull together."""

    replay = True
    players = ("red", "blue")
    rope = 0

    def pull(self, player: str) -> None:
        self.act_together({player: ("pull", {})})

    def act_together(self, moves) -> None:
        self.rope += len(moves)

    def show(self, player: str) -> str:
        return f"{player}: {self.rope}"


def test_several_players_in_one_game(tmp_path) -> None:
    options = {"mode": "co-op", "max_actions": 4, "replay": True, "out": tmp_path}
    report = playtester.run("random", game=Rope, **options)
    # what they only say to each other never reaches the game
    assert report.replay == "confirmed" and 1 <= report.data["replay"]["actions"] <= 8


def test_the_command_and_the_settings(tmp_path) -> None:
    settings = (
        '[game]\npython = "playtester.examples.lantern:Lantern"\n[agent]\nreplay = true\nmodel = "random"\n'
    )
    assert read_settings(settings, tmp_path / "playtester.toml").agent.replay
    (tmp_path / "playtester.toml").write_text(settings.replace("replay = true\n", ""), encoding="utf-8")
    words = [sys.executable, "-m", "playtester", "run", "--max-actions", "6", "--replay", "--out", "out"]
    done = subprocess.run(
        words,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(REPO)},
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Replay: confirmed" in done.stdout
    assert json.loads((tmp_path / "out/report.json").read_text())["replay"]["result"] == "confirmed"


def test_an_agent_over_mcp_is_held_to_the_rule_too(tmp_path) -> None:
    from playtester.agents.mcp import ACT, START, Table
    from playtester.agents.run import Plan
    from playtester.agents.session import FINISH_TOOL
    from playtester.examples.lantern import Lantern

    plan = Plan("random", replay=True, seed=2, out=tmp_path / "out", root=tmp_path)
    table = Table(plan, lambda: playtester.open_game(Lantern))
    assert not table.call(START, {}).is_error
    table.call(ACT, {"actions": [{"name": "listen", "arguments": {}}]})
    needed = {name: "x" for name in FINISH_TOOL.schema["required"]}
    table.call(FINISH_TOOL.name, needed)
    table.close()
    assert json.loads((tmp_path / "out/report.json").read_text())["replay"]["result"] == "confirmed"
