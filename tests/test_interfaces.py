import dataclasses

import pytest

from interfaces import (
    Action,
    Check,
    ImageContent,
    Replay,
    ReplayStep,
    Status,
    TextContent,
    ToolCall,
    ToolResult,
    ToolSpec,
    Verdict,
    canonical_json,
    content_hash,
)

REPLAY = Replay(
    "someone/game",
    "1.0.0",
    {"x": 0},
    (ReplayStep(Action("click", 2, {"at": [1, 2]}), {"x": 1}, "mine"),),
    Status.WON,
    {"resimulate": False},
)
VERDICT = Verdict(passed=True, reward=0.5, summary="ok", checks=(Check("a", passed=True),), metrics={"n": 1})


def test_canonical_json_is_the_same_for_equal_data():
    assert canonical_json({"b": 1, "a": "é"}) == '{"a":"é","b":1}'
    assert content_hash({"b": 1, "a": 2}) == content_hash({"a": 2, "b": 1})
    with pytest.raises(ValueError):
        canonical_json(float("nan"))


@pytest.mark.parametrize(
    "value",
    [
        Action("up", 1, {"x": 3}),
        ToolCall("move", {"direction": "up"}, 2),
        ToolSpec("move", "Move.", {"type": "object"}),
        ToolResult((TextContent("hi"), ImageContent("aGk=")), is_error=True, follow_up="look"),
        ToolResult((), wait=True),
        VERDICT,
        dataclasses.replace(VERDICT, winner=1),
        REPLAY,
    ],
    ids=lambda v: type(v).__name__,
)
def test_round_trip(value):
    assert type(value).from_json(value.to_json()) == value


def test_bad_data_is_refused():
    with pytest.raises(ValueError, match="unknown content"):
        ToolResult.from_json({"content": [{"type": "video"}]})
    with pytest.raises(ValueError, match="reward"):
        Verdict(passed=True, reward=1.1, summary="")
    with pytest.raises(ValueError, match="winner"):
        Verdict(passed=False, reward=0, summary="", winner=0)
    for winner in (True, -1, "a"):
        with pytest.raises(ValueError, match="winner"):
            Verdict.from_json({**VERDICT.to_json(), "winner": winner})
    with pytest.raises(TypeError):
        Verdict.from_json({**VERDICT.to_json(), "passed": "yes"})
    for value in (VERDICT, REPLAY):
        with pytest.raises(ValueError, match="schema"):
            type(value).from_json({**value.to_json(), "schema": "other/1"})
