"""The solution wins, and a record that the session could not have written gets nothing."""

import json
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
sys.path[:0] = [str(p) for p in (ENVIRONMENT, TASK / "shared", TASK / "session", TASK / "verifier")]

from xxtaskxx_rules import MAX_ACTIONS, new_game  # noqa: E402
from xxtaskxx_session import Session  # noqa: E402
from xxtaskxx_verify import grade  # noqa: E402

from interfaces import ToolCall  # noqa: E402

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))
RULES = f"task/shared/{new_game.__module__}.py"
OLD_SOLUTION = "task/solution/actions.json does not win your game. Win it in the browser and copy the moves"


def verdict_of(tmp_path, record):
    file = tmp_path / "session.json"
    file.write_text(json.dumps(record), encoding="utf-8")
    problem = ""
    try:
        return grade(file)[0]
    except RuntimeError as error:
        problem = str(error)
    pytest.fail(problem, pytrace=False)


def test_the_solution_wins(tmp_path):
    session = Session()
    for entry in SOLUTION:
        reply = session.call(ToolCall.from_json(entry))
        assert not reply.is_error, f"{OLD_SOLUTION}. {reply.content[0].text}"
    verdict = verdict_of(tmp_path, session.export())
    assert verdict.passed, f"{OLD_SOLUTION}. It is {verdict.summary}"
    assert verdict.reward == 1.0


def test_the_session_refuses_nonsense_and_stops_at_the_limit(tmp_path):
    session = Session()
    for actions in (None, [], ["?"], [["up"]]):
        assert session.call(ToolCall("act", {"actions": actions})).is_error
    assert session.export() == {"actions": []}
    session.call(ToolCall("act", {"actions": [new_game().action_names()[0]] * (MAX_ACTIONS + 5)}))
    assert len(session.export()["actions"]) <= MAX_ACTIONS
    assert verdict_of(tmp_path, session.export()).checks[0].passed


@pytest.mark.parametrize("record", [[], {}, {"actions": "up"}, {"actions": ["?"]}, {"actions": [["up"]]}])
def test_a_forged_record_gets_nothing(tmp_path, record):
    verdict = verdict_of(tmp_path, record)
    assert (verdict.passed, verdict.reward) == (False, 0.0)


def test_doing_nothing_gets_nothing(tmp_path):
    verdict = verdict_of(tmp_path, {"actions": []})
    assert not verdict.passed, "the game is won before anybody has moved"
    assert verdict.reward == 0.0, f"progress() in {RULES} must be 0 at the start"
    assert not grade(tmp_path / "missing.json")[0].passed
    too_many = {"actions": [new_game().action_names()[0]] * (MAX_ACTIONS + 1)}
    assert not verdict_of(tmp_path, too_many).passed
