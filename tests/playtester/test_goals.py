"""Goals with a name in playtester.toml: `[goals.<name>]`."""

import json
from pathlib import Path

import pytest

from playtester import cli
from playtester.agents.run import run
from playtester.report.compare import comparable
from playtester.scheduler import Playtest, schedule
from playtester.settings import SettingsError, load_settings
from playtester.taste import cycle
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
"""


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
    assert first_text(top.path) == "Floor 40" and first_text(cellar.path) == "Floor 0"
    assert top.data["goal"] == {"name": "top", "text": "Reach the top."}
    assert top.data["limits"]["actions"] == 2 and cellar.data["limits"]["actions"] == 9
    assert run(goal="top", max_actions=1).data["limits"]["actions"] == 1  # who starts it has the last word
    assert comparable(top.data, again.data) and not comparable(top.data, cellar.data)
    assert cli.run(["run", "--goal", "top"]) == 0


def test_a_schedule_plays_every_goal_from_one_folder(tower: Path) -> None:
    results = schedule([Playtest(tower, goal="top"), Playtest(tower, goal="cellar")])
    assert [r.name for r in results] == ["Tower, top", "Tower, cellar"]
    assert [r.report and r.report.data["goal"]["name"] for r in results] == ["top", "cellar"]
    assert results[0].path and first_text(results[0].path) == "Floor 40"
    (wrong,) = schedule([Playtest(tower, goal="tpo")])
    assert "Did you mean `top`?" in wrong.error


@pytest.mark.parametrize(
    ("wrong", "says"),
    [
        ("[goals.a]\nmax_actions = 3", "the goal `a` has no text"),
        ('[goals.a]\ntext = "Go."\nmax_minutes = 0', "`max_minutes` must be more than 0"),
        ('[goals.a]\ntext = "Go."\nmax_action = 3', "Did you mean `max_actions`?"),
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
