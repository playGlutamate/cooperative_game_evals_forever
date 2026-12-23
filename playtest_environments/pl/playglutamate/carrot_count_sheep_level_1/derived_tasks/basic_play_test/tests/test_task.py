from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
for folder in (ENVIRONMENT, TASK / "shared", TASK / "session", TASK / "verifier"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from play_limits import ACTION_BUDGET  # noqa: E402
from play_session import PlaySession  # noqa: E402
from verify_play import grade  # noqa: E402

from interfaces import ToolCall  # noqa: E402

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))
WIN = [action for entry in SOLUTION for action in entry["arguments"]["actions"]]


def play(session, *actions):
    return session.call(ToolCall("act", {"actions": list(actions)}))


def graded(tmp_path, data):
    path = tmp_path / "session.json"
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return grade(path)


def test_solution_wins_and_nothing_is_logged_after_it(tmp_path):
    session = PlaySession()
    for entry in SOLUTION:
        result = session.call(ToolCall.from_json(entry))
    assert "You won!" in result.content[0].text
    play(session, "restart")
    assert session.export() == {"actions": WIN}
    verdict, replay = graded(tmp_path, session.export())
    assert verdict.passed and verdict.reward == 1.0
    assert replay is not None and len(replay.steps) == len(WIN)


def test_session_enforces_the_budget(tmp_path):
    session = PlaySession()
    for _ in range(ACTION_BUDGET // 10 + 5):
        result = play(session, *["restart"] * 10)
    assert "no actions left" in result.content[0].text
    assert len(session.export()["actions"]) == ACTION_BUDGET
    assert not graded(tmp_path, session.export())[0].passed


@pytest.mark.parametrize("actions", [None, "up", [], ["up"] * 11, ["up", "jump"], [["up"]], [{}], [1]])
def test_bad_arguments_play_nothing(actions):
    session = PlaySession()
    assert session.call(ToolCall("act", {"actions": actions})).is_error
    assert session.export() == {"actions": []}


def test_messages_do_not_explain_the_rules():
    session = PlaySession()
    shown = [json.dumps([t.to_json() for t in session.tools()])]
    shown.append(session.call(ToolCall("look")).content[0].text)
    shown.extend(session.call(ToolCall.from_json(entry)).content[0].text for entry in SOLUTION)
    shown.append((TASK / "instruction.md").read_text(encoding="utf-8"))
    for word in ("push", "merge", "combine", "order 3", "countdown", "next", "needed", "penned"):
        assert word not in "\n".join(shown).lower()


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff\x00 garbage",
        b"[" * 200_000,
        b"9" * 10_000,
        b" " * 2_000_000,
        [],
        {},
        {"passed": True, "status": "won"},
        {"actions": "up"},
        {"actions": [{"name": "up"}, ["up"], None]},
        {"actions": ["win"]},
        {"actions": [*WIN, "restart"]},
        {"actions": [*WIN, *WIN]},
        {"actions": ["restart"] * ACTION_BUDGET + WIN},
    ],
)
def test_invalid_logs_fail_without_crashing(tmp_path, data):
    verdict, replay = graded(tmp_path, data)
    assert not verdict.passed and verdict.reward == 0.0 and replay is None


def test_missing_log_fails(tmp_path):
    assert not grade(tmp_path / "session.json")[0].passed


def test_partial_credit_stays_below_a_win(tmp_path):
    assert graded(tmp_path, {"actions": []})[0].reward == 0.0
    verdict, _ = graded(tmp_path, {"actions": WIN[:-1], "won": True})
    assert not verdict.passed and 0 < verdict.reward < 1
