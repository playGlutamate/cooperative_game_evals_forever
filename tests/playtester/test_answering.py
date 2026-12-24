"""Which model really answered: a player, a judge and a feedback agent."""

import json
from pathlib import Path

import pytest

from playtester.agents.answering import is_another
from playtester.agents.interface import PlayerError, UsageError
from playtester.agents.run import Plan, play, run
from playtester.cli import run as command_line
from playtester.examples.lantern import Lantern
from playtester.games import open_game
from playtester.scheduler import Playtest, schedule
from playtester.taste.judge import judge, load_taste
from tests.playtester.fake_model import FakeModel, call, one_after_the_other, says
from tests.playtester.test_agents import LAST
from tests.playtester.test_taste_judge import brain, record

PLAYS = (says("Up!", call("move", direction="up")), says("Done.", call("finish_playtest", **LAST)))


@pytest.mark.parametrize(
    ("asked", "answered", "another"),
    [
        ("claude-haiku-5-5", "claude-haiku-5-5", False),
        ("claude-haiku-5-5", "claude-haiku-5-5-20261001", False),
        ("claude-opus-5[1m]", "claude-opus-5", False),
        ("claude-opus-5-6", "us.anthropic.claude-opus-5-6-20261101-v1:0", False),
        ("opus", "claude-opus-5-6", False),
        ("claude-opus-5-6", "claude-opus-5-5", True),
        ("claude-opus-5-6", "claude-sonnet-5-6", True),
        ("opus", "claude-sonnet-5-6", True),
        ("small-one", "small-one-q4", False),  # we cannot tell
        ("claude-opus-5-6", "the-one-behind-my-gateway", False),
    ],
)
def test_names_of_one_model(asked: str, answered: str, another: bool) -> None:
    assert is_another(asked, answered) == another


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    def start(brain, name: str) -> FakeModel:  # type: ignore[no-untyped-def]
        model = FakeModel(brain, name=name)
        monkeypatch.setenv("OPENAI_BASE_URL", model.url)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        return model

    return start


def played(root: Path, asked: str):  # type: ignore[no-untyped-def]
    plan = Plan(f"openai:{asked}", root=root)
    return play(plan, lambda: open_game(Lantern), say=lambda _: None).data["players"][0]


def test_the_report_names_who_answered(tmp_path: Path, server) -> None:  # type: ignore[no-untyped-def]
    with server(one_after_the_other(*PLAYS), "small-one-q4"):
        player = played(tmp_path, "small-one")
    assert (player["agent"], player["answered_by"]) == ("openai:small-one", ["small-one-q4"])
    assert player["problem"] is None and player["actions"] == 1


def test_another_model_ends_the_play_and_the_record_stays(tmp_path: Path, server) -> None:  # type: ignore[no-untyped-def]
    names = iter(["claude-opus-5-6", "claude-sonnet-5-6"])

    def switches(body: dict) -> dict:
        model.named["model"] = next(names)
        return PLAYS[0]

    with server(switches, "claude-opus-5-6") as model:
        player = played(tmp_path, "claude-opus-5-6")
    assert player["answered_by"] == ["claude-opus-5-6", "claude-sonnet-5-6"]
    assert player["problem"] == "claude-opus-5-6 was asked for, but claude-sonnet-5-6 answered"
    assert player["actions"] == 1 and player["output_tokens"] == 40  # what it used is counted


def test_a_judge_is_named_and_another_one_hands_in_nothing(tmp_path: Path, server) -> None:  # type: ignore[no-untyped-def]
    run = record(tmp_path / "one")
    with server(brain(), "claude-sonnet-5-6"):
        with pytest.raises(PlayerError, match="claude-sonnet-5-6 answered"):
            judge(run, "openai:claude-opus-5-6")
        assert load_taste(run) is None
        assert judge(run, "openai:claude-sonnet-5-6").answered_by == ("claude-sonnet-5-6",)
    taste = load_taste(run)
    assert taste is not None and taste.answered_by == ("claude-sonnet-5-6",)
    assert json.loads((run / "report.json").read_text())["taste"]["answered_by"] == ["claude-sonnet-5-6"]


def test_a_judgement_from_before_can_still_be_read(tmp_path: Path, server) -> None:  # type: ignore[no-untyped-def]
    run = record(tmp_path / "one")
    with server(brain(), "small-one"):
        judge(run, "openai:small-one")
    data = json.loads((run / "taste.json").read_text())
    del data["answered_by"]
    (run / "taste.json").write_text(json.dumps(data))
    taste = load_taste(run)
    assert taste is not None and taste.answered_by == ()


# Only some models

ONLY = """[game]
python = "playtester.examples.lantern:Lantern"
[agent]
allowed = ["openai:small-one", "claude-sonnet-5-6"]
[judge]
allowed = ["claude-sonnet-5-6"]
"""


@pytest.fixture
def strict(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "playtester.toml").write_text(ONLY, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_other_models_are_refused_before_anything_happens(strict: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    judged = record(strict / ".playtester" / "runs" / "one")
    for words in (
        ("run", "--agent", "claude-haiku-5-5", "--yes"),
        ("run", "--agent", "random", "--agent", "opus", "--mode", "multi", "--yes"),
        ("judge", "one", "--yes"),  # our own default is not on the list
        ("judge", "one", "--model", "claude-opus-5-6", "--estimate"),
        ("improve", "one", "--yes"),
        ("fun", "--yes"),
        ("fun", "--agent", "claude-sonnet-5-6", "--yes"),  # its judge
    ):
        assert command_line(words) == 2, words
        assert "is not allowed here" in capsys.readouterr().err, words
    with pytest.raises(UsageError, match="claude-opus-5-6 is not allowed"):
        judge(judged)
    (failed,) = schedule([Playtest(strict, agents="claude-haiku-5-5")])
    assert "is not allowed here" in failed.error
    assert [one.name for one in judged.parent.iterdir()] == ["one"]
    assert command_line(["run", "--agent", "random", "--max-actions", "2"]) == 0


@pytest.mark.parametrize(
    ("name", "problem"),
    [
        ("small-one", None),
        ("small-one-2026-12-01", None),
        ("", "the server did not say whether it was small-one that answered"),
    ],
)
def test_the_list_also_holds_for_who_answers(strict: Path, server, name, problem) -> None:  # type: ignore[no-untyped-def]
    with server(one_after_the_other(*PLAYS), name):
        assert run("openai:small-one").data["players"][0]["problem"] == problem
    with server(one_after_the_other(*PLAYS), "another"), pytest.raises(PlayerError, match="another answered"):
        run("openai:small-one")


def test_the_game_names_its_judge(strict: Path, server) -> None:  # type: ignore[no-untyped-def]
    toml = ONLY.replace("[judge]\nallowed", '[judge]\nmodel = "openai:mine"\nallowed')
    toml = toml.replace('["claude-sonnet-5-6"]\n', '["openai:mine"]\n')
    (strict / "playtester.toml").write_text(toml, encoding="utf-8")
    one = record(strict / ".playtester" / "runs" / "one")
    with server(brain(), "mine"):
        assert judge(one).judge_model == "openai:mine"
    with server(brain(), ""), pytest.raises(PlayerError, match="did not say"):
        judge(one)
