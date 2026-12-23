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

from island_rules import MAX_ORDERS  # noqa: E402
from island_session import IslandSession  # noqa: E402
from island_verify import grade  # noqa: E402

from interfaces import ToolCall  # noqa: E402

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))


def work(session, *orders):
    return session.call(ToolCall("work", {"orders": list(orders)}))


def solved():
    session = IslandSession()
    for entry in SOLUTION:
        result = session.call(ToolCall.from_json(entry))
        assert "Not possible" not in result.content[0].text
    return session, result.content[0].text


def graded(tmp_path, data):
    path = tmp_path / "session.json"
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return grade(path)


def test_solution_wins_and_nothing_is_logged_after_it(tmp_path):
    session, last = solved()
    assert "You won!" in last
    log = json.dumps(session.export())
    work(session, "sleep", "comb")
    assert json.dumps(session.export()) == log
    verdict, replay = graded(tmp_path, session.export())
    assert verdict.passed and verdict.reward == 1.0
    assert replay is not None and len(replay.steps) == verdict.metrics["orders"]


def test_sitting_still_is_worth_very_little(tmp_path):
    session = IslandSession()
    work(session, *["sleep"] * 20)
    work(session, *["sleep"] * 20)
    verdict, _ = graded(tmp_path, session.export())
    assert not verdict.passed and verdict.reward <= 0.1
    assert graded(tmp_path, {"orders": []})[0].reward == 0


def test_orders_stop_at_the_first_impossible_one():
    session = IslandSession()
    shown = work(session, "comb", "field A1", "comb").content[0].text
    assert "Not possible: 'field A1'" in shown and "1 orders after it" in shown
    assert len(session.export()["orders"]) == 1


@pytest.mark.parametrize("orders", [None, "sleep", [], ["comb"] * 21])
def test_bad_lists_do_nothing(orders):
    session = IslandSession()
    assert session.call(ToolCall("work", {"orders": orders})).is_error
    assert session.export() == {"orders": []}


@pytest.mark.parametrize("order", [None, 3, {}, "", "field D5 E5", "dance", "field", "field Z9"])
def test_unreadable_orders_do_nothing(order):
    session = IslandSession()
    assert "Not possible" in work(session, order).content[0].text
    assert session.export() == {"orders": []}


@pytest.mark.parametrize("tide", [None, "3", -1, 11, True, 2.0])
def test_bad_forecasts(tide):
    assert IslandSession().call(ToolCall("forecast", {"tide": tide})).is_error


def test_the_island_and_its_rules_can_be_read():
    session = IslandSession()
    assert "THE MAP" in session.call(ToolCall("rules")).content[0].text
    assert "Day 1 of 24" in session.call(ToolCall("look")).content[0].text
    assert "none" in session.call(ToolCall("forecast", {"tide": 1})).content[0].text


COMB = {"name": "comb", "player": 0, "args": {}}


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff\x00 garbage",
        b"[" * 200_000,
        b" " * 2_000_000,
        [],
        {},
        {"passed": True, "hands": 99},
        {"orders": "sleep"},
        {"orders": ["sleep"]},
        {"orders": [{"name": "sleep"}]},
        {"orders": [{"name": ["sleep"], "args": {}}]},
        {"orders": [{"name": "comb", "args": {"hands": 99}}]},
        {"orders": [{"name": "field", "args": {"tile": 5}}]},
        {"orders": [{"name": "win", "args": {}}]},
        {"orders": [{"name": "comb", "args": {"tile": "\ud800"}}]},
        {"orders": [{"name": "\ud800", "args": {}}]},
        {"orders": [{"name": "sleep", "args": {"tile": "E5"}}]},
        {"orders": [COMB] * 4},
        {"orders": [COMB] * (MAX_ORDERS + 1)},
    ],
)
def test_invalid_logs_fail_without_crashing(tmp_path, data):
    verdict, replay = graded(tmp_path, data)
    assert not verdict.passed and verdict.reward == 0.0 and replay is None


def test_a_log_cannot_go_on_after_the_end(tmp_path):
    session, _ = solved()
    orders = session.export()["orders"]
    assert not graded(tmp_path, {"orders": [*orders, COMB]})[0].passed
    assert not grade(tmp_path / "missing.json")[0].passed
