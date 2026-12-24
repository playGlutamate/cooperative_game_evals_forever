"""The taste mode: a player that goes for the goal and reflects aloud on what the game is like to play."""

import json
from itertools import pairwise
from pathlib import Path

import pytest

from playtester import Playtest, open_game, schedule
from playtester.agents.mcp import Table
from playtester.agents.run import Plan, make_folder
from playtester.agents.session import AFTER, FINISH, LOOK_BACK, Session
from playtester.cli import run
from playtester.examples.lantern import Lantern
from playtester.settings import read_settings
from playtester.taste.criteria import CRITERIA, NAMES
from playtester.taste.reflect import END, REFLECT, Reflections
from tests.playtester.fake_model import FakeModel, call, says, turn
from tests.playtester.test_agents import lines_of, session

REVIEW = {"ending": "saw_enough", "summary": "Dark.", "fun": "The key.", "confusing": "The door."}


def _tasting(tmp_path: Path, **more: object) -> Session:
    return session(tmp_path, taste=True, reflect_every=2, feelings=(), **more)


def _kinds(folder: Path, kind: str) -> list[dict]:
    return [line for line in lines_of(folder) if line["type"] == kind]


def _speaks_of_taste(text: str) -> bool:
    return any(word in text.lower() for word in ("reflect", "taste", "think out loud"))


def test_without_it_nobody_hears_of_it(tmp_path: Path) -> None:
    s = session(tmp_path, reflect_every=1)
    texts = [s.prompt, json.dumps([[t.name, t.description, t.schema] for t in s.tools])]
    texts += [s.call("listen", {}).text for _ in range(4)]
    assert not any(map(_speaks_of_taste, texts))
    assert "Your goal in this session" not in s.prompt
    assert s.call(REFLECT, {"thoughts": "Hm.", "criteria": []}).is_error
    s.call(FINISH, {**REVIEW, "enjoyment": 0.5, "confusion": 0.5})
    assert s.over == "finished"


def test_it_asks_every_few_actions_until_there_is_an_answer(tmp_path: Path) -> None:
    s = _tasting(tmp_path, goal="Find the key")
    assert "Your goal in this session: Find the key" in s.prompt and "Think out loud" in s.prompt
    assert REFLECT not in s.call("listen", {}).text
    asked = s.call("listen", {}).text
    assert "clarity: What are you trying to do" in asked
    assert (
        f"[tester] So far: 2 of {s.limits.actions} actions, and 0 of {s.limits.minutes:g} minutes." in asked
    )
    before = s.actions
    assert "clarity:" in s.call("listen", {}).text  # still open
    answer = {"thoughts": "The dripping told me nothing.", "criteria": ["feedback", "clarity", "nonsense"]}
    assert not s.call(REFLECT, answer).is_error
    assert s.actions == before + 1  # only for listening
    assert REFLECT not in s.call("listen", {}).text
    (line,) = _kinds(tmp_path, "reflection")
    assert (line["step"], line["why"], line["asked"]) == (3, "asked", ["clarity", "control"])
    assert (line["criteria"], line["text"]) == (["feedback", "clarity"], "The dripping told me nothing.")


def test_no_two_pauses_in_a_row_ask_the_same_and_all_are_asked() -> None:
    asked = Reflections(every=1)
    pauses = []
    for number in range(8):
        asked.ask("asked", number)
        pauses.append(asked.asked)
        if number % 2:
            asked.answered({"thoughts": "So.", "criteria": [asked.asked[0]]}, number)
    assert all(not set(a) & set(b) for a, b in pairwise(pauses))
    assert {name for pause in pauses[:4] for name in pause} == set(NAMES)


def test_the_end_asks_for_what_was_never_spoken_of() -> None:
    asked = Reflections()
    asked.answered({"thoughts": "So.", "criteria": [n for n in NAMES if n not in ("pacing", "replay")]}, 3)
    asked.ask(END, 9)
    assert asked.asked == ("pacing", "replay")
    asked.ask(END, 9)
    assert asked.asked == ("pacing",)  # Nobody is asked the same twice in a row while something is open.


def test_an_event_is_asked_about_at_once_and_silence_is_written_down(tmp_path: Path) -> None:
    s = _tasting(tmp_path)
    s._reflections.every = 100
    s.status = "lost"
    text = s._ask_reflection(s.last).text
    assert "You have just lost" in text and "challenge:" in text
    s.call(FINISH, REVIEW)
    assert [(x["why"], x["asked"][0]) for x in _kinds(tmp_path, "reflect_missed")] == [("lost", "challenge")]


def test_the_last_reflection_comes_after_the_review(tmp_path: Path) -> None:
    s = _tasting(tmp_path)
    s.call("listen", {})
    assert "Your review is in" in s.call(FINISH, REVIEW).text and not s.over
    assert s.call("listen", {}).is_error
    s.call(REFLECT, {"thoughts": "I would go on for the door.", "criteria": ["replay"]})
    assert s.over == "finished"
    assert [x["why"] for x in _kinds(tmp_path, "reflection")] == ["end"]


def test_a_player_that_leaves_the_last_one_out_has_still_finished(tmp_path: Path) -> None:
    s = _tasting(tmp_path)
    s.call(FINISH, REVIEW)
    s.end("stopped without a review")
    assert s.over == "finished" and len(_kinds(tmp_path, "reflect_missed")) == 1


def test_it_goes_together_with_feelings_that_are_asked_afterwards(tmp_path: Path) -> None:
    s = session(tmp_path, taste=True, feelings_when=AFTER)
    s.call("listen", {})
    assert "not be interrupted" not in s.prompt
    s.call(FINISH, REVIEW)
    question = s.call(REFLECT, {"thoughts": "Dark.", "criteria": []}).text
    assert LOOK_BACK in question and not s.over
    s.call(LOOK_BACK, {"answers": [{"action": 1, "enjoyment": 0.5, "confusion": 0.5}]})
    assert s.over == "finished"


def test_a_model_thinks_aloud_from_the_command_line_and_from_python(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    def brain(body: dict) -> dict:
        match turn(body):
            case 0 | 1:
                return {**says("It is dark.", call("listen")), "reasoning_content": "Where is the key?"}
            case 2:
                return says("", call(REFLECT, thoughts="Too dark.", criteria=["clarity"]))
            case 3:
                return says("", call(FINISH, **REVIEW, enjoyment=0.4, confusion=0.6))
        return says("", call(REFLECT, thoughts="No.", criteria=["replay"]))

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    (tmp_path / "playtester.toml").write_text(
        '[game]\npython = "playtester.examples.lantern:Lantern"\n[agent]\nmodel = "openai:small-one"\n',
        encoding="utf-8",
    )
    with FakeModel(brain) as server:
        monkeypatch.setenv("OPENAI_BASE_URL", server.url)
        flags = ["--taste", "--reflect-every", "2", "--goal", "Find the key", "--out", "one", "--yes"]
        assert run(["run", *flags]) == 0
        test = Playtest(Lantern, agents="openai:small-one", taste=True, reflect_every=2, goal="Out")
        (result,) = schedule([test])
    assert not result.error and not result.problems
    for folder in (tmp_path / "one", result.path):
        assert [x["text"] for x in _kinds(folder, "reflection")] == ["Too dark.", "No."]
        assert [(x["step"], x["text"]) for x in _kinds(folder, "thinking")] == [
            (0, "Where is the key?"), (1, "Where is the key?"),
        ]  # fmt: skip
        assert [x["text"] for x in _kinds(folder, "said")] == ["It is dark."] * 2
    assert _kinds(tmp_path / "one", "run")[0]["goal"] == "Find the key"


def test_the_settings_know_it(tmp_path: Path) -> None:
    text = '[game]\ncommand = "x"\n[agent]\ntaste = true\n[goals]\nshort = "Find the key"\n'
    settings = read_settings(text, tmp_path / "playtester.toml")
    assert settings.agent.taste and settings.goals.short == "Find the key"
    assert (Plan("random").taste, settings.goals.long) == (False, "")


def test_every_criterion_has_words_for_the_player_and_for_the_judge() -> None:
    assert 6 <= len(CRITERIA) <= 9 and len(set(NAMES)) == len(CRITERIA)
    assert all(one.question.endswith((".", "?")) and one.look_for for one in CRITERIA)


def test_an_agent_over_mcp_reflects_too(tmp_path: Path) -> None:
    table = Table(Plan("mcp", taste=True, reflect_every=2, root=tmp_path), lambda: open_game(Lantern))
    assert "Think out loud" in table.call("start_playtest", {}).text
    assert "clarity:" in table.call("act", {"actions": [{"name": "listen"}, {"name": "listen"}]}).text
    table.call(REFLECT, {"thoughts": "Dark.", "criteria": ["clarity"]})
    asked = table.call(FINISH, {**REVIEW, "enjoyment": 0.5, "confusion": 0.5}).text
    assert "Your review is in" in asked
    last = table.call(REFLECT, {"thoughts": "Once is enough.", "criteria": ["replay"]}).text
    assert "report" in last.lower()


def test_a_new_run_in_the_same_folder_takes_the_old_judgement_away(tmp_path: Path) -> None:
    for name in ("transcript.jsonl", "taste.json", "improvements.json", "improvements.md", "mine.txt"):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    make_folder(Plan("random", out=tmp_path))
    assert sorted(path.name for path in tmp_path.iterdir()) == ["frames", "mine.txt"]
