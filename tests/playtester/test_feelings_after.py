"""Feelings that are asked only after the play, so that the player goes for the goal undisturbed."""

import json
from pathlib import Path

import pytest

import playtester
from playtester import Playtest, schedule
from playtester.agents.mcp import Table
from playtester.agents.run import Plan
from playtester.agents.session import AFTER, FINISH, LOOK_BACK, Session
from playtester.examples.lantern import Lantern
from tests.playtester.fake_model import FakeModel, call, says, turn
from tests.playtester.test_agents import lines_of, session

REVIEW = {"ending": "saw_enough", "summary": "Dark.", "fun": "The key.", "confusing": "The door."}
WORDS = ("feel", "enjoy", "tension", "0 to 1")


def _undisturbed(tmp_path: Path) -> Session:
    return session(tmp_path, feelings=("enjoyment", "confusion"), feelings_every=2, feelings_when=AFTER)


def _speaks_of_feelings(text: str) -> bool:
    return any(word in text.lower() for word in WORDS)


def test_nothing_speaks_of_feelings_until_the_review_is_in(tmp_path: Path) -> None:
    s = _undisturbed(tmp_path)
    offered = json.dumps([[t.name, t.description, t.schema] for t in s.tools])
    assert not _speaks_of_feelings(s.prompt) and not _speaks_of_feelings(offered)
    said = [s.call("listen", {}).text for _ in range(5)]
    assert not any("[tester] How" in text or _speaks_of_feelings(text) for text in said)
    assert s.call(LOOK_BACK, {"answers": []}).is_error  # There is no question yet.
    question = s.call(FINISH, REVIEW).text
    assert not s.over
    for moment in ("action 0: start of the game", "action 2: listen", "action 4: listen", "action 5: listen"):
        assert moment in question
    assert s.call("listen", {}).is_error  # It has stopped playing.
    wrong = s.call(LOOK_BACK, {"answers": [{"action": 3, "enjoyment": 0.5, "confusion": 0.5}]})
    assert wrong.is_error and "one of 0, 2, 4, 5" in wrong.text
    assert s.call(LOOK_BACK, {"answers": [{"action": 2, "enjoyment": 5, "confusion": 0}]}).is_error
    answers = [{"action": n, "enjoyment": n / 10, "confusion": 0.2, "note": "So."} for n in (0, 2, 5)]
    assert not s.call(LOOK_BACK, {"answers": answers}).is_error
    assert s.over == "finished"
    lines = list(lines_of(tmp_path))
    assert [(x["step"], x["values"]["enjoyment"], x["why"]) for x in lines if x["type"] == "feel"] == [
        (0, 0.0, AFTER), (2, 0.2, AFTER), (5, 0.5, AFTER),
    ]  # fmt: skip
    assert [x["step"] for x in lines if x["type"] == "feel_missed"] == [4]  # Counted, not filled in.


def test_a_player_that_does_not_answer_has_still_finished(tmp_path: Path) -> None:
    s = _undisturbed(tmp_path)
    s.call("listen", {})
    s.call(FINISH, REVIEW)
    s.end("stopped without a review")
    assert s.over == "finished"
    assert [x["step"] for x in lines_of(tmp_path) if x["type"] == "feel_missed"] == [0, 1]


def test_a_model_plays_undisturbed_and_the_report_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def brain(body: dict) -> dict:
        if turn(body) < 6:
            assert not _speaks_of_feelings(json.dumps(body))
            return says("", call("listen"))
        if turn(body) == 6:
            return says("", call(FINISH, **REVIEW))
        answers = [{"action": n, "enjoyment": 0.6, "confusion": 0.1} for n in (0, 5, 6)]
        return says("", call(LOOK_BACK, answers=answers))

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with FakeModel(brain) as server:
        monkeypatch.setenv("OPENAI_BASE_URL", server.url)
        test = Playtest(Lantern, agents="openai:small-one", feelings_when="after", max_actions=20)
        (result,) = schedule([test])
    assert (result.error, result.problems) == ("", [])
    assert [one["action"] for one in result.feelings] == [0, 5, 6]
    assert (result.enjoyment, result.confusion) == (0.6, 0.1)
    assert result.report.data["feelings_when"] == "after"
    assert "these are memories" in (result.path / "report.md").read_text(encoding="utf-8")


def test_an_agent_over_mcp_is_asked_after_its_review(tmp_path: Path) -> None:
    plan = Plan("mcp", feelings_when=AFTER, feelings_every=2, root=tmp_path)
    table = Table(plan, lambda: playtester.open_game(Lantern))
    offered = json.dumps([[t.name, t.description, t.schema] for t in table.tools()])
    welcome = table.call("start_playtest", {}).text
    assert not _speaks_of_feelings(offered) and not _speaks_of_feelings(welcome)
    table.call("act", {"actions": [{"name": "listen"}, {"name": "listen"}]})
    assert "action 2" in table.call(FINISH, REVIEW).text
    last = table.call(LOOK_BACK, {"answers": [{"action": 2, "enjoyment": 0.3, "confusion": 0.9}]})
    assert not last.is_error and "report" in last.text.lower()


def test_a_wrong_word_is_an_error_at_once() -> None:
    (result,) = schedule([Playtest(Lantern, agents="random", feelings_when="later")])  # type: ignore[arg-type]
    assert "during or after" in result.error
