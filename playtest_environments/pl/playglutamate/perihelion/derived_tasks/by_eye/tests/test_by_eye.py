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

from by_eye_rules import LAUNCH_BUDGET  # noqa: E402
from by_eye_session import ByEyeSession  # noqa: E402
from by_eye_verify import grade  # noqa: E402
from perihelion.env import PerihelionEnv  # noqa: E402

from core.rollouts import resimulate  # noqa: E402
from interfaces import ImageContent, ToolCall  # noqa: E402

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))
WIN = [[a["arguments"]["angle"], a["arguments"]["power"]] for a in SOLUTION]
MISS = [90, 0]


def graded(tmp_path, data):
    path = tmp_path / "session.json"
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return grade(path)


def launch(session, angle, power):
    return session.call(ToolCall("launch", {"angle": angle, "power": power}))


def words(result):
    return " ".join(c.text for c in result.content if not isinstance(c, ImageContent))


def test_solution_wins_and_nothing_is_logged_after_it(tmp_path):
    session = ByEyeSession()
    results = [session.call(ToolCall.from_json(entry)) for entry in SOLUTION]
    assert [sum(isinstance(c, ImageContent) for c in r.content) for r in results] == [2, 2, 1]
    assert "You won the game!" in words(results[-1])
    launch(session, *MISS)
    assert len(session.export()["launches"]) == len(WIN)
    verdict, replay = graded(tmp_path, session.export())
    assert verdict.passed and verdict.reward == 1.0
    assert replay is not None
    assert [step.action.name for step in replay.steps] == ["launch", "next", "launch", "next", "launch"]
    assert resimulate(PerihelionEnv(), replay) is None


def test_session_enforces_the_budget(tmp_path, monkeypatch):
    session = ByEyeSession()
    picture = session._picture()
    monkeypatch.setattr(session, "_picture", lambda: picture)
    for _ in range(LAUNCH_BUDGET + 3):
        result = launch(session, *MISS)
    assert "no launches left" in words(result)
    assert len(session.export()["launches"]) == LAUNCH_BUDGET
    assert not graded(tmp_path, session.export())[0].passed


@pytest.mark.parametrize(
    "aim",
    [
        (None, 5),
        ("1", 5),
        (True, 5),
        (0, 101),
        (0, -1),
        (999, 5),
        (float("nan"), 5),
        (10**400, 5),
        (5, -(10**400)),
        ([], {}),
    ],
)
def test_bad_aims_launch_nothing(aim):
    session = ByEyeSession()
    assert launch(session, *aim).is_error
    assert session.export() == {"launches": []}


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff garbage",
        b"[" * 50_000,
        b" " * 200_000,
        [],
        {},
        {"won": True},
        {"launches": "x"},
        {"launches": [1, 2]},
        {"launches": [[1, 2, 3]]},
        {"launches": [["a", None]]},
        b'{"launches": [[NaN, 5]]}',
        b'{"launches": [[1e999, 5]]}',
        {"launches": [[10**400, 5]]},
        {"launches": [[0, 1000]]},
        {"launches": [*WIN, MISS]},
        {"launches": [MISS] * LAUNCH_BUDGET + WIN},
    ],
)
def test_invalid_logs_fail_without_crashing(tmp_path, data):
    verdict, replay = graded(tmp_path, data)
    assert not verdict.passed and verdict.reward == 0.0 and replay is None


def test_partial_credit_stays_below_a_win(tmp_path):
    assert not grade(tmp_path / "missing.json")[0].passed
    assert graded(tmp_path, {"launches": []})[0].reward == 0.0
    verdict, _ = graded(tmp_path, {"launches": WIN[:2]})
    assert not verdict.passed and 0 < verdict.reward < 1
    assert verdict.metrics["levels_cleared"] == 2
