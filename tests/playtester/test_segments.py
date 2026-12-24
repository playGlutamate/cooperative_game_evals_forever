"""Segments: parts of one game, each with its own start, goal and limits."""

import json
from pathlib import Path

import pytest

import playtester
from playtester import Playtest, cli, load_settings, open_game, schedule
from playtester.report.compare import comparable, compare
from playtester.scheduler import ScheduleError, read_plan
from playtester.settings import SettingsError, read_settings

RIVER = """\
import os

class River:
    '''A river, and a lighthouse on the other side.'''
    name = "River"
    actions = [{"name": "row"}]

    def __init__(self): self.reset()
    def reset(self): self.at = int(os.environ.get("START_FROM", "0"))
    def act(self, name, arguments): self.at += 1
    def observe(self):
        return {"text": f"You are at {self.at}, by {os.environ.get('LIGHT', 'day')}.",
                "status": "won" if self.at >= 9 else "playing"}

class Harbour(River):
    name = "Harbour"
"""
SETTINGS = """\
[game]
python = "river:River"
env = { LIGHT = "moonlight" }
[agent]
model = "random"
max_actions = 2
[segments.start]
[segments.night]
env = { START_FROM = 7 }
goal = "Find the lighthouse."
max_actions = 5
max_cost = 0.5
taste = true
[segments.harbour]
python = "river:Harbour"
env = { LIGHT = "dusk" }
"""


@pytest.fixture(autouse=True)
def river(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "river.py").write_text(RIVER)
    (tmp_path / "playtester.toml").write_text(SETTINGS)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _start(segment: str) -> str:
    settings = load_settings()
    with open_game(settings.at(segment) if segment else settings) as game:
        assert game.reset().text == game.reset().text  # a reset comes back to the start of the segment
        return f"{game.info.name}: {game.reset().text}"


def test_each_segment_starts_where_it_says(river: Path) -> None:
    assert _start("") == "River: You are at 0, by moonlight."
    assert _start("start") == "River: You are at 0, by moonlight."
    assert _start("night") == "River: You are at 7, by moonlight."
    night = load_settings().at("night").agent
    assert (night.max_cost, night.taste, load_settings().agent.taste) == (0.5, True, False)
    assert _start("harbour") == "Harbour: You are at 0, by dusk."


def test_what_a_segment_says_counts_and_flags_count_more(river: Path) -> None:
    report = playtester.run(segment="night")
    assert (report.status, report.data["segment"], report.data["goal"]) == (
        "won", "night", "Find the lighthouse.",
    )  # fmt: skip
    assert report.data["limits"]["actions"] == 5
    assert "Only this part of the game was played: night." in (report.path / "report.md").read_text()
    whole = playtester.run()
    assert (whole.data["segment"], whole.data["goal"], whole.data["limits"]["actions"]) == ("", "", 2)
    assert not comparable(whole.data, report.data)
    assert "Different parts of the game were played." in compare(whole.data, report.data)["alike"]

    flags = ["--segment", "night", "--goal", "Turn back.", "--max-actions", "1", "--out", "one"]
    assert cli.run(["run", *flags]) == 0
    said = json.loads((river / "one" / "report.json").read_text())
    assert (said["segment"], said["goal"], said["limits"]["actions"]) == ("night", "Turn back.", 1)


def test_a_person_can_play_one(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.run(["play", "--segment", "night", "row"]) == 0
    assert "You are at 8" in capsys.readouterr().out


def test_a_plan_plays_all_or_some(river: Path) -> None:
    (river / "plan.toml").write_text('[[playtest]]\ngame = "."\nsegments = "all"\nname = "River"\n')
    results = schedule(read_plan(river / "plan.toml")[0])
    assert [(r.name, r.segment, r.status, r.error) for r in results] == [
        ("River, start", "start", "playing", ""),
        ("River, night", "night", "won", ""),
        ("River, harbour", "harbour", "playing", ""),
    ]
    good, bad = schedule([Playtest(".", segments=["night", "nigth"])])
    assert good.status == "won"
    assert (bad.status, bad.segment) == ("failed", "nigth") and "Did you mean `night`?" in bad.error


def test_a_plan_can_switch_the_rules(river: Path) -> None:
    (river / "plan.toml").write_text('[[playtest]]\ngame = "."\ntaste = true\nreplay = false\n')
    (playtest,), _ = read_plan(river / "plan.toml")
    assert (playtest.taste, playtest.replay) == (True, False)
    (river / "plan.toml").write_text('[[playtest]]\ngame = "."\ntaste = "yes"\n')
    with pytest.raises(ScheduleError, match="`taste` cannot be 'yes'"):
        read_plan(river / "plan.toml")


def test_a_plan_cannot_ask_an_object_for_a_segment() -> None:
    class Lamp:
        def switch(self) -> str:
            return "Click."

    (result,) = schedule([Playtest(Lamp, agents="random", segments="night")])
    assert "A Python object has no segments." in result.error


@pytest.mark.parametrize(
    ("more", "message"),
    [
        ("[segments.night]\nmax_action = 3", r"line 4: \[segments.night\] has no setting `max_action`"),
        ("[segments.night]\nmax_actions = 0", r"line 4: `max_actions` must be more than 0"),
        ("[segments.night]\nseed = -1", r"line 4: `seed` must be from 0"),
        ('[segments.night]\npython = "river.py"', r"line 4: `python` must be a module and a name"),
        ('[segments.night]\nurl = "x.html"', r"line 4: \[segments.night\] has `url`, but \[game\] has none"),
        ("[segments]\nnight = 3", r"line 4: `night` must be a section"),
    ],
)
def test_mistakes_name_the_line(more: str, message: str) -> None:
    with pytest.raises(SettingsError, match=message):
        read_settings(f'[game]\npython = "river:River"\n{more}\n', Path("playtester.toml"))
