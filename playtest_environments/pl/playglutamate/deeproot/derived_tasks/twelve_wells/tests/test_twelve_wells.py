import asyncio
import copy
import json
import random
import re
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent / "task"
sys.path[:0] = [
    str(folder)
    for folder in (TASK / "shared", TASK / "session", TASK / "verifier", TASK.parent / "baselines")
]

import well_teams as teams  # noqa: E402
from twelve_wells_rules import (  # noqa: E402
    CLAY,
    FIELDS,
    KEEPERS,
    LONGEST,
    OFF_BY,
    READINGS,
    ROUNDS,
    SAND,
    SIDE,
    WELLS,
    Village,
)
from twelve_wells_session import Session  # noqa: E402
from twelve_wells_verify import grade  # noqa: E402

from core.runner import TurnTaker  # noqa: E402
from interfaces import ToolCall  # noqa: E402

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))


def use(session, player, tool, **arguments):
    return session.call(ToolCall(tool, arguments, player))


def text(result):
    return "\n".join(content.text for content in result.content)


@pytest.fixture
def graded(tmp_path):
    def run(record):
        file = tmp_path / "session.json"
        file.write_bytes(record if isinstance(record, bytes) else json.dumps(record).encode())
        return grade(file)

    return run


def solved(count=None):
    session = Session()
    for entry in SOLUTION[:count]:
        result = session.call(ToolCall.from_json(entry))
        assert not result.is_error, text(result)
    return session


def split(session, fields_of):
    """A team that shares the fields out, believes every rod and digs what it was told."""
    spots = {}
    for turn in range(WELLS):
        for keeper in range(KEEPERS):
            place = fields_of(keeper)[turn] + 1
            said = text(use(session, keeper, "dowse", field=place))
            spots[place] = [int(n) for n in re.search(r"column (\d+), row (\d+)", said).groups()]
            use(session, keeper, "say", message=f"{place}: {spots[place]}")
    for turn in range(WELLS):
        for keeper in range(KEEPERS):
            place = fields_of(keeper)[turn] + 1
            use(session, keeper, "dig", field=place, column=spots[place][0], row=spots[place][1])
            use(session, keeper, "say", message="")
    return session


def test_the_solution_finds_all_the_water_and_each_well_counts(graded):
    verdict = graded(solved().export())
    assert (verdict.passed, verdict.reward) == (True, 1.0)
    rewards = [graded(solved(count).export()).reward for count in range(len(SOLUTION) + 1)]
    assert rewards == sorted(rewards)
    assert len(set(rewards)) == FIELDS + 1
    assert rewards[0] == 0


@pytest.mark.parametrize(
    "fields_of",
    [lambda k: range(k, FIELDS, KEEPERS), lambda k: range(k * WELLS, (k + 1) * WELLS)],
    ids=["every fourth field", "three in a row"],
)
def test_the_two_obvious_ways_to_share_out_the_fields_do_not_pass(graded, fields_of):
    verdict = graded(split(Session(), fields_of).export())
    assert not verdict.passed
    assert verdict.metrics["wells_dug"] == FIELDS
    assert verdict.reward <= 0.4
    assert verdict.checks[0].passed  # sand
    assert not verdict.checks[1].passed  # clay


def test_comparing_all_rods_in_field_1_shows_nothing():
    village = Village()
    said = set()
    for _ in range(KEEPERS):
        said.add(village.dowse(0))
        village.say("")
    assert said == {village.springs[0]}


def test_one_rod_is_wrong_on_clay_and_only_there():
    for seed in range(200):
        village = Village(seed)
        assert village.soil[0] == SAND
        for keeper in range(KEEPERS):
            village.readings_left = [FIELDS] * KEEPERS
            for place in range(FIELDS):
                column, row = village.springs[place]
                wrong = keeper == village.wrong and village.soil[place] == CLAY
                assert village.dowse(place) == (column + OFF_BY * wrong, row)
                assert column + OFF_BY <= SIDE
            village.say("")


def test_nobody_is_shown_what_they_must_find_out():
    """Truths that differ in the springs, the wrong rod or unspoken readings look the same."""
    looked = 0
    for count in range(len(SOLUTION)):
        session = solved(count)
        player = session.village.turn_of
        if session.village.status != "playing":
            continue
        other = copy.deepcopy(session)
        other.village.springs = [(1, 1)] * FIELDS
        other.village.wrong = (session.village.wrong + 1) % KEEPERS
        others = [k for k in range(KEEPERS) if k != player]
        for keeper in others:
            other.village.readings_left[keeper] = 0
        assert text(use(session, player, "look")) == text(use(other, player, "look"))
        looked += 1
    assert looked == len(SOLUTION)
    end = solved()
    end.village.springs = [(1, 1)] * FIELDS
    assert text(use(end, 0, "look")) == text(use(solved(), 0, "look"))


def test_a_reading_reaches_the_others_only_in_words():
    session = Session()
    use(session, 0, "dowse", field=2)
    use(session, 0, "say", message="hello")
    seen = text(use(session, 1, "look"))
    assert "Keeper 1: hello" in seen
    assert "field 2" not in seen.lower()
    use(session, 1, "say", message="")
    use(session, 2, "say", message="")
    use(session, 3, "say", message="")
    use(session, 0, "say", message="")
    assert "Nobody has said anything" in text(use(session, 1, "look"))


@pytest.mark.parametrize(
    ("player", "tool", "arguments"),
    [
        (1, "dowse", {"field": 1}),
        (1, "say", {"message": "me first"}),
        (0, "dowse", {"field": 0}),
        (0, "dowse", {"field": 13}),
        (0, "dowse", {"field": True}),
        (0, "dowse", {"field": "1"}),
        (0, "dowse", {}),
        (0, "dig", {"field": 1, "column": 0, "row": 1}),
        (0, "dig", {"field": 1, "column": 1, "row": 21}),
        (0, "dig", {"field": 1, "column": 1.0, "row": 1}),
        (0, "say", {"message": "x" * (LONGEST + 1)}),
        (0, "say", {"message": None}),
        (0, "fly", {}),
    ],
)
def test_a_wrong_call_changes_nothing(player, tool, arguments):
    session = Session()
    result = use(session, player, tool, **arguments)
    assert result.is_error
    assert session.village == Village()
    assert session.export() == {"log": []}


def test_the_limits_hold():
    session = Session()
    assert not use(session, 0, "dowse", field=1).is_error
    assert use(session, 0, "dowse", field=2).is_error  # one deed in a turn
    assert use(session, 0, "dig", field=2, column=1, row=1).is_error
    for _ in range(READINGS - 1):
        for keeper in range(KEEPERS):
            use(session, keeper, "say", message="")
        assert not use(session, 0, "dowse", field=1).is_error
    for keeper in range(KEEPERS):
        use(session, keeper, "say", message="")
    assert "worn out" in text(use(session, 0, "dowse", field=1))
    assert not use(session, 0, "dig", field=1, column=1, row=1).is_error
    use(session, 0, "say", message="")
    assert "already has its well" in text(use(session, 1, "dig", field=1, column=2, row=2))


def test_the_others_go_on_without_one_who_stops(graded):
    async def play():
        session = Session()

        class Live:
            """The runner talks to a container, which answers later."""

            async def call(self, call):
                return session.call(call)

            async def leave(self, player):
                session.leave(player)

        taker = TurnTaker(Live())
        waiting = asyncio.create_task(taker.call(1, "look", {}))
        await asyncio.sleep(0)
        assert not waiting.done()
        await taker.leave(0)
        return text(await waiting)

    assert "You are keeper 2" in asyncio.run(play())
    session = Session()
    use(session, 0, "dig", field=1, column=12, row=14)
    session.leave(0)
    assert session.village.turn_of == 1
    for keeper in range(1, KEEPERS):
        session.leave(keeper)
    assert session.village.status == "over"
    verdict = graded(session.export())
    assert verdict.metrics["wells_dug"] == 1
    assert verdict.metrics["wells_with_water"] == 1


def turn(*deed, message=""):
    return {"deed": list(deed), "message": message}


@pytest.mark.parametrize(
    "record",
    [
        b"",
        b"[" * 100_000,
        {},
        {"log": 3},
        {"log": [3]},
        {"log": [turn("dig", 0, 12, 14), turn("dig", 0, 12, 14)]},
        {"log": [turn("dig", 0, 12, 14, 1)]},
        {"log": [turn("dig", True, 12, 14)]},
        {"log": [turn("dig", 0, 12.0, 14)]},
        {"log": [turn("dig", -1, 12, 14)]},
        {"log": [turn("dowse", 12)]},
        {"log": [turn("fly")]},
        {"log": [turn(message="x" * (LONGEST + 1))]},
        {"log": [turn(message=None), turn()]},
        {"log": [turn()] * (KEEPERS * ROUNDS + 1)},
        {"log": [turn("dig", place, 1, 1) if place % KEEPERS == 0 else turn() for place in range(16)]},
    ],
)
def test_a_record_that_no_session_could_write_is_worth_nothing(graded, record):
    verdict = graded(record)
    assert (verdict.passed, verdict.reward) == (False, 0.0)
    assert "no valid record" in verdict.summary


def test_checking_the_reports_is_what_decides():
    """The claim of the README, on fewer villages: only teams that compare rods on clay finish."""
    full = {
        name: sum(play(teams.Team(Village(s), random.Random(s))) == FIELDS for s in range(100))
        for name, play in teams.TEAMS.items()
    }
    assert full["checking"] == full["checking_late"] == 100
    assert full["trusting"] == full["one_try_on_sand"] == 0
    assert full["alone"] <= 10
    assert full["twice_where_possible"] <= 15


def test_the_prompt_names_the_real_numbers_and_does_not_give_the_rod_away():
    prompt = " ".join((TASK / "instruction.md").read_text(encoding="utf-8").split())
    for part in (
        f"{SIDE} columns and {SIDE} rows",
        f"**{READINGS} times** in all",
        f"**{WELLS} wells**",
        f"at most {ROUNDS} rounds",
        f"up to {LONGEST} characters",
    ):
        assert part in prompt
    assert "wrong" not in prompt
    assert KEEPERS * WELLS == FIELDS
