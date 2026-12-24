"""Goals with a name in playtester.toml: `[goals.<name>]`."""

import json
from pathlib import Path

import pytest

from playtester import cli
from playtester.agents.record import Recorder
from playtester.agents.run import run
from playtester.games import open_game
from playtester.report.compare import comparable
from playtester.scheduler import Playtest, ScheduleError, read_plan, schedule
from playtester.settings import SettingsError, load_settings
from playtester.taste import cycle
from playtester.taste.trajectory import read
from tests.playtester.test_agents import session
from tests.playtester.test_fun import Steps, steps  # noqa: F401 - a fixture

GAME = """
import os

class Tower:
    name = "Tower"
    actions = ({"name": "up", "description": "Climb"},)

    def reset(self, seed=0):
        self.floor = int(os.environ.get("FLOOR", "0"))

    def act(self, name, arguments):
        self.floor += 1

    def observe(self):
        return {"text": f"Floor {self.floor}"}

class Cellar(Tower):
    def reset(self, seed=0):
        self.floor = -seed
"""
SETTINGS = """[game]
name = "Tower"
python = "tower:Tower"
[agent]
model = "random"
max_actions = 9
[goals]
short = "Climb a little."
[goals.top]
text = "Reach the top."
max_actions = 2
env = { FLOOR = "40" }
[goals.cellar]
text = "Find the cellar."
python = "tower:Cellar"
seed = 5
taste = true
"""


class Door:
    """Won with the first action."""

    name = "Door"
    actions = ({"name": "open", "description": "Open it"},)

    def reset(self, seed=0):
        self.open = False

    def act(self, name, arguments):
        self.open = True

    def observe(self):
        return {"text": f"Open: {self.open}", "status": "won" if self.open else "playing"}


@pytest.fixture
def tower(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "tower.py").write_text(GAME, encoding="utf-8")
    (tmp_path / "playtester.toml").write_text(SETTINGS, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def first_text(folder: Path) -> str:
    lines = [json.loads(line) for line in (folder / "transcript.jsonl").read_text("utf-8").splitlines()]
    return next(line["text"] for line in lines if line["type"] == "step")


def test_a_goal_brings_its_start_and_its_limits(tower: Path) -> None:
    top, again, cellar = run(goal="top"), run(goal="top"), run(goal="cellar")
    assert first_text(top.path) == "Floor 40" and first_text(cellar.path) == "Floor -5"
    assert top.data["goal"] == {"name": "top", "text": "Reach the top."}
    assert top.data["limits"]["actions"] == 2 and cellar.data["limits"]["actions"] == 9
    assert run(goal="top", max_actions=1).data["limits"]["actions"] == 1  # who starts it has the last word
    assert comparable(top.data, again.data) and not comparable(top.data, cellar.data)
    assert cli.run(["run", "--goal", "top"]) == 0


@pytest.mark.parametrize("part", [True, False])
def test_the_end_of_a_part_is_not_the_end_of_the_game(tmp_path: Path, part: bool) -> None:
    Recorder(tmp_path).write("run", goal_name="door" if part else "")
    s = session(tmp_path, lambda: open_game(Door), part=part)
    shown, again = s.call("open", {}).text, s.call("open", {}).text
    judged = next(e.text for e in read(tmp_path).entries if e.kind == "step" and "won" in e.text)
    assert ("YOU WON." in shown) != part and ("not the game's own ending" in shown) == part
    assert ("this part of the game has ended" in again) == part
    assert ("the part of the game that this session plays is won" in judged) == part


def test_a_plan_can_say_how_often_to_reflect(tmp_path: Path) -> None:
    text = '[[playtest]]\ngame = "."\ntaste = true\nreflect_every = 4\nreplay = true\n'
    (tmp_path / "plan.toml").write_text(text, encoding="utf-8")
    assert read_plan(tmp_path / "plan.toml")[0][0].reflect_every == 4


def test_a_schedule_plays_every_goal_from_one_folder(tower: Path) -> None:
    results = schedule([Playtest(tower, goal="top"), Playtest(tower, goal="cellar")])
    assert [r.name for r in results] == ["Tower, top", "Tower, cellar"]
    assert [r.report and r.report.data["goal"]["name"] for r in results] == ["top", "cellar"]
    assert results[0].path and first_text(results[0].path) == "Floor 40"
    every = schedule([Playtest(tower, goal="all", name="T")])
    assert [(r.name, r.error) for r in every] == [("T, top", ""), ("T, cellar", "")]
    assert [first_text(r.path) for r in every if r.path] == ["Floor 40", "Floor -5"]
    (wrong,) = schedule([Playtest(tower, goal="tpo")])
    assert "Did you mean `top`?" in wrong.error


def test_a_goal_may_leave_it_to_the_game_to_say_what_to_do(
    tower: Path, capsys: pytest.CaptureFixture
) -> None:
    (tower / "playtester.toml").write_text(SETTINGS + "[goals.roof]\nmax_actions = 1\n", encoding="utf-8")
    report = run(goal="roof")
    assert report.data["goal"] == {"name": "roof", "text": ""}
    assert "Your goal in this session" not in (report.path / "transcript.jsonl").read_text("utf-8")
    assert "the player was told nothing about it" in (report.path / "report.md").read_text("utf-8")
    assert cli.run(["fun", "--agent", "claude-haiku-5-5", "--goal", "roof", "--estimate"]) == 0
    assert "Goal: whatever the game itself asks for." in capsys.readouterr().out


def test_env_under_game_counts_for_python_too(tower: Path) -> None:
    whole = SETTINGS.replace("[agent]", 'env = { FLOOR = "3" }\n[agent]')
    (tower / "playtester.toml").write_text(whole, encoding="utf-8")
    assert first_text(run().path) == "Floor 3" and first_text(run(goal="top").path) == "Floor 40"


def test_a_person_can_start_there_too(tower: Path, capsys: pytest.CaptureFixture) -> None:
    assert cli.run(["play", "--goal", "top", "up"]) == 0
    said = capsys.readouterr()
    assert "Floor 41" in said.out and "Your goal: Reach the top." in said.err
    assert cli.run(["play", "--goal", "Reach the moon.", "up"]) == 2


def test_a_plan_can_switch_the_rules(tower: Path) -> None:
    plan = tower / "plan.toml"
    plan.write_text('[[playtest]]\ngame = "."\ngoal = "all"\ntaste = true\nreplay = false\n')
    (playtest,), _ = read_plan(plan)
    assert (playtest.taste, playtest.replay) == (True, False)
    plan.write_text('[[playtest]]\ngame = "."\ntaste = "yes"\n')
    with pytest.raises(ScheduleError, match="`taste` cannot be 'yes'"):
        read_plan(plan)


@pytest.mark.parametrize(
    ("wrong", "says"),
    [
        ('[goals.a]\ntext = "Go."\nmax_minutes = 0', "`max_minutes` must be more than 0"),
        ('[goals.a]\ntext = "Go."\nmax_action = 3', "Did you mean `max_actions`?"),
        ('[goals.a]\ntext = "Go."\nseed = -1', "`seed` must be from 0"),
        ('[goals.a]\ntext = "Go."\npython = "a.py"', "must be a module and a name"),
        ('[goals.a]\ntext = "Go."\nurl = "x.html"', "has `url`, but [game] has none"),
        ('[goals.short]\ntext = "Go."', "`short` must be a text in quotes"),
    ],
)
def test_mistakes_are_explained(tmp_path: Path, wrong: str, says: str) -> None:
    (tmp_path / "playtester.toml").write_text(f'[game]\npython = "a:A"\n{wrong}\n', encoding="utf-8")
    with pytest.raises(SettingsError) as error:
        load_settings(tmp_path)
    assert says in f"{error.value.message} {error.value.fix}"


def test_fun_plays_a_named_goal_and_can_stop_after_the_judge(
    steps: Steps,  # noqa: F811
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    toml = SETTINGS.replace("tower:Tower", "game:Game").replace('model = "random"\n', "")
    (tmp_path / "playtester.toml").write_text(toml, encoding="utf-8")
    words = ["fun", "--yes", "--goal", "top", "--no-improve"]
    assert cli.run([*words, "--estimate"]) == 0
    said = capsys.readouterr().out
    assert "Goal: Reach the top." in said and "2 actions" in said and "suggests changes" not in said
    steps.names()
    assert cli.run(words) == 0
    ran = next(one for one in steps.called if one[0] == "run")
    assert (ran[ran.index("--goal") + 1], ran[ran.index("--max-actions") + 1]) == ("top", "2")
    assert steps.names() == ["doctor", "run", "judge"]
    assert cli.run(words) == 0  # done, so it plays again
    assert steps.names() == ["doctor", "run", "judge"]
    assert cli.run(words[:-1]) == 0  # the suggestions can still come later
    assert steps.names() == ["improve"]
    assert cli.run(["fun", "--yes", "--goal", "Reach the moon."]) == 2
    assert "[goals.first_steps]" in capsys.readouterr().err
    assert cycle.LENGTHS["short"].actions == 60
