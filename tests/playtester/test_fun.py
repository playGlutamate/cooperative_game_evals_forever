"""`playtester fun` without a model: the paid steps are replaced, and only leave their files."""

import json
import sys
from pathlib import Path

import pytest

from playtester import cli
from playtester.agents import run as playing
from playtester.agents.prices import Estimate
from playtester.errors import PlaytesterError
from playtester.report import write
from playtester.taste import cycle, improve, judge
from playtester.taste.contract import IMPROVEMENTS_FILE, TASTE_FILE

FILES = {"judge": TASTE_FILE, "improve": IMPROVEMENTS_FILE}
SETTINGS = '[game]\npython = "game:Game"\n[goals]\nshort = "Water three lamps."\n'
IMPROVEMENT = {"title": "Light the door", "effort": "small"}


class Steps:
    """Stands for the other commands, and remembers what was called."""

    def __init__(self) -> None:
        self.called: list[tuple[str, ...]] = []
        self.fails = ""

    def __call__(self, name: str, *words: str) -> int:
        self.called.append((name, *words))
        if name == self.fails:
            raise PlaytesterError("The model did not answer.", "Try later.")
        if name == "run":
            folder = Path(words[words.index("--out") + 1])
            folder.mkdir(parents=True)
            (folder / "transcript.jsonl").write_text("")
        elif name in FILES:
            (Path(words[0]) / FILES[name]).write_text(json.dumps({"improvements": [IMPROVEMENT]}))
        return 0

    def names(self) -> list[str]:
        names = [words[0] for words in self.called]
        self.called.clear()
        return names


@pytest.fixture
def steps(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Steps:
    (tmp_path / "playtester.toml").write_text(SETTINGS)
    monkeypatch.chdir(tmp_path)
    steps = Steps()
    monkeypatch.setattr(cycle, "call", steps)
    monkeypatch.setattr(playing, "offer", lambda plan, open_game: ("", Estimate(0.1, 0.2)))
    for module in (judge, improve):
        monkeypatch.setattr(module, "estimate", lambda actions, price, pictures=0: Estimate(0.1, 0.4))

    class Report:
        path = tmp_path
        data = {"players": [{"actions": 14}]}  # noqa: RUF012

    monkeypatch.setattr(write, "write_report", lambda folder: Report)
    return steps


def test_it_goes_the_whole_way(steps: Steps, capsys: pytest.CaptureFixture) -> None:
    assert cli.run(["fun", "--yes"]) == 0
    run = next(words for words in steps.called if words[0] == "run")
    for flag, value in (("--max-minutes", "5"), ("--agent", cycle.PLAYER)):
        assert run[run.index(flag) + 1] == value
    assert run[run.index("--goal") + 1].startswith(
        "Water three lamps. This session is meant to last about 5 minutes."
    )
    assert steps.names() == ["doctor", "run", "judge", "improve"]
    said = capsys.readouterr().out
    assert "done after 14 of 60 actions" in said
    assert "$0.30 to $1.12" in said
    assert "1. Light the door  (small)" in said
    assert "\nImprovements: " in said

    # A playtest that is complete is not gone on with.
    assert cli.run(["fun", "--yes", "--length", "long"]) == 0
    assert "no goal for `long`" in capsys.readouterr().out


def test_a_failure_is_not_paid_for_twice(steps: Steps, capsys: pytest.CaptureFixture) -> None:
    for fails, expected in (
        ("judge", ["doctor", "run", "judge"]),
        ("improve", ["judge", "improve"]),
        ("", ["improve"]),
    ):
        steps.fails = fails
        assert cli.run(["fun", "--yes"]) == (2 if fails else 0)
        assert steps.names() == expected
        assert ("Try later. What was done so far is kept" in capsys.readouterr().err) == bool(fails)


def test_the_game_may_lie_elsewhere(
    steps: Steps, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    (tmp_path / "elsewhere").mkdir()
    monkeypatch.chdir(tmp_path / "elsewhere")
    steps.fails = "judge"
    assert cli.run(["fun", "..", "--yes"]) == 2
    assert len(list((tmp_path / ".playtester/runs").iterdir())) == 1
    assert "playtester fun --yes .." in capsys.readouterr().err
    assert cli.run(["fun", "nowhere"]) == 2


def test_all_steps_share_one_limit(steps: Steps, capsys: pytest.CaptureFixture) -> None:
    assert cli.run(["fun", "--yes", "--max-cost", "1.5", "--judge", "sonnet"]) == 0
    paid = [words for words in steps.called if "--max-cost" in words]
    assert sum(float(words[words.index("--max-cost") + 1]) for words in paid) == pytest.approx(1.5, abs=0.001)
    assert [words[words.index("--model") + 1] for words in paid[1:]] == ["sonnet", "sonnet"]
    assert "It stops at $1.50" in capsys.readouterr().out


def test_an_unknown_price_is_said(steps: Steps, capsys: pytest.CaptureFixture) -> None:
    assert cli.run(["fun", "--estimate", "--judge", "claude-new-model"]) == 0
    assert "there is no estimate" in capsys.readouterr().out


def test_a_given_price_is_only_for_models_that_are_not_claude(
    steps: Steps, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-key")
    assert cli.run(["fun", "--yes", "--judge", "openai:new-model", "--price", "2/8"]) == 0
    assert [w[0] for w in steps.called if "--price" in w] == ["judge", "improve"]


def test_another_player_plays_again(steps: Steps) -> None:
    steps.fails = "judge"
    cli.run(["fun", "--yes"])
    steps.names()
    cli.run(["fun", "--yes", "--agent", "claude-sonnet-5-6"])
    assert "run" in steps.names()  # another player: another playtest


def test_nothing_is_paid_without_a_yes(
    steps: Steps, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setattr(sys, "stdin", open(__file__))  # not a terminal
    assert cli.run(["fun", "--estimate"]) == 0
    assert cli.run(["fun"]) == 2
    assert steps.names() == ["doctor", "doctor"]
    assert "Add --yes" in capsys.readouterr().err


def test_buttons_at_random_have_no_opinion(steps: Steps, capsys: pytest.CaptureFixture) -> None:
    assert cli.run(["fun", "--yes", "--agent", "random"]) == 2
    assert "no opinion" in capsys.readouterr().err
