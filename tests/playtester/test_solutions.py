"""`playtester check`: solutions win, waiting does not. And the two things that it needs."""

import json
from pathlib import Path

import pytest

from playtester import cli
from playtester.agents.run import run
from playtester.settings import SettingsError, load_settings
from playtester.solutions import check

GAME = """
import os
from playtester.adapters.python.playtester_adapter import Refused

class Kettle:
    '''Boil the water.'''
    name = "Kettle"
    actions = (
        {"name": "heat"},
        {"name": "wait", "arguments": {"type": "object", "properties": {
            "seconds": {"type": "number", "minimum": 0.1, "maximum": 10}}, "required": ["seconds"]}},
    )
    drift = 0

    def reset(self):
        self.heat = int(os.environ.get("HEAT", "0"))
        self.photos = 0

    def act(self, name, arguments):
        if name == "heat" and self.heat < 0:
            raise Refused("It is frozen.")
        self.heat += self.drift * arguments["seconds"] if name == "wait" else 10 * int(os.environ.get("EXACT", "0"))

    def observe(self):
        return {"text": f"{self.heat} degrees", "status": "won" if self.heat >= 100 else "playing"}

    def screenshot(self):
        raise RuntimeError("nobody should ask for a picture")

class Sunny(Kettle):
    drift = 50
"""  # noqa: E501
SETTINGS = """\
[game]
python = "kettle:Kettle"
[agent]
max_actions = 5
[check]
env = { EXACT = 1 }
[goals.boil]
solution = "boil.txt"
[goals.warm]
env = { HEAT = 80, EXACT = 0 }
solution = "warm.txt"
"""


@pytest.fixture(autouse=True)
def kettle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "kettle.py").write_text(GAME)
    (tmp_path / "playtester.toml").write_text(SETTINGS)
    (tmp_path / "boil.txt").write_text("heat\n" * 10)  # more than max_actions, which is for players
    (tmp_path / "warm.txt").write_text("# only two\nheat\nheat\n")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_solutions_win_and_waiting_does_not(capsys: pytest.CaptureFixture[str]) -> None:
    found = check(load_settings())
    assert [(c.goal, c.kind, c.ok, c.status, c.actions, c.why) for c in found] == [
        ("boil", "solution", True, "won", 10, ""),
        ("boil", "idle", True, "playing", 5, ""),
        ("warm", "solution", True, "won", 2, ""),
        ("warm", "idle", True, "playing", 5, ""),
    ]
    data = json.loads((found[2].path / "report.json").read_text())
    assert data["goal"]["name"] == "warm" and not data["findings"]  # no picture was asked for

    assert cli.run(["check", "--goal", "boil", "--json"]) == 0
    said = capsys.readouterr()
    assert [(one["kind"], one["ok"]) for one in json.loads(said.out)] == [("solution", True), ("idle", True)]
    assert "ok    boil: waiting does not win, playing after 5 actions" in said.err


def test_what_is_wrong_is_said(kettle: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (kettle / "boil.txt").write_text("heat\nheat\n")
    (kettle / "warm.txt").unlink()
    more = SETTINGS + '[goals.cold]\nenv = { HEAT = -5 }\nsolution = "boil.txt"\n'
    more += '[goals.done]\nenv = { HEAT = 100 }\nsolution = "boil.txt"\n[goals.free]\n'
    (kettle / "playtester.toml").write_text(more + 'python = "kettle:Sunny"\n')
    assert cli.run(["check"]) == 1
    said = capsys.readouterr().out
    for line in (
        "FAIL  boil: the solution does not win: playing after 2 actions, 0 of them refused",
        "FAIL  warm: the file for `solution` is no use: cannot read the moves",
        "FAIL  cold: the solution does not win: playing after 2 actions, 2 of them refused",
        "FAIL  done: waiting wins, after 0 actions",
        "--    free: has no `solution`, so only waiting is tried",
        "FAIL  free: waiting wins, after 2 actions",
    ):
        assert line in said, said


def test_the_whole_game_and_waiting_in_your_own_way(kettle: Path) -> None:
    (kettle / "wait.txt").write_text("wait seconds=10\n" * 7)
    game = '[game]\npython = "kettle:Kettle"\n[check]\nenv = { EXACT = 1 }\n'
    (kettle / "playtester.toml").write_text(game + 'solution = "boil.txt"\nidle = "wait.txt"\n')
    assert [(c.goal, c.ok, c.actions) for c in check(load_settings())] == [("", True, 10), ("", True, 7)]


def test_nothing_to_check_is_no_success(kettle: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.run(["check", "--goal", "bowl"]) == 2
    (kettle / "playtester.toml").write_text('[game]\npython = "kettle:Kettle"\n')
    assert cli.run(["check"]) == 2
    assert "There is no solution to check." in capsys.readouterr().err


def test_a_crash_is_not_a_win(kettle: Path) -> None:
    (kettle / "kettle.py").write_text(
        GAME.replace("self.heat += ", "self.heat += os._exit(3) if name == 'heat' else ")
    )
    (solution, _) = check(load_settings(), ["boil"])
    assert (solution.ok, solution.why) == (False, "the game crashed or hung")


def test_pictures_can_be_left_out(kettle: Path) -> None:
    picture = "from playtester.examples.lantern import png\n        return png([[(9, 9, 9)]], 9)"
    (kettle / "kettle.py").write_text(
        GAME.replace('raise RuntimeError("nobody should ask for a picture")', picture)
    )
    settings = ["run", "--agent", "idle", "--max-actions", "2"]
    assert cli.run([*settings, "--out", "with"]) == 0 and any((kettle / "with" / "frames").iterdir())
    assert cli.run([*settings, "--no-pictures", "--out", "without"]) == 0
    assert not any((kettle / "without" / "frames").iterdir())


def test_a_wrong_name_is_explained(kettle: Path) -> None:
    (kettle / "playtester.toml").write_text(SETTINGS.replace("env = { EXACT", "envs = { EXACT"))
    with pytest.raises(SettingsError, match=r"\[check\] has no setting `envs`"):
        run("idle")
