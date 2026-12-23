import json
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
sys.path[:0] = [str(p) for p in (ENVIRONMENT, TASK / "shared", TASK / "session", TASK / "verifier")]

from through_the_wood_rules import MAX_PICKS, SEED, new_game  # noqa: E402
from through_the_wood_session import Session  # noqa: E402
from through_the_wood_verify import grade  # noqa: E402
from wickerwood.env import Wickerwood  # noqa: E402
from wickerwood.text import RULES  # noqa: E402

from core.rollouts import resimulate  # noqa: E402
from interfaces import ToolCall  # noqa: E402

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))
PICKS = [entry["arguments"]["number"] for entry in SOLUTION]


def pick(session, number):
    return session.call(ToolCall("pick", {"number": number}))


@pytest.fixture
def graded(tmp_path):
    def run(record):
        file = tmp_path / "session.json"
        file.write_bytes(record if isinstance(record, bytes) else json.dumps(record).encode())
        return grade(file)

    return run


def test_the_solution_wins_and_plays_back(graded):
    session = Session()
    for number in PICKS:
        assert not pick(session, number).is_error
    assert "YOU WON" in session.call(ToolCall("look")).content[0].text
    assert "The run is over" in pick(session, 1).content[0].text
    assert session.export() == {"picks": PICKS}
    verdict, replay = graded(session.export())
    assert (verdict.passed, verdict.reward) == (True, 1.0) and all(c.passed for c in verdict.checks)
    assert resimulate(Wickerwood(), replay) is None


def test_every_floor_counts(graded):
    rewards = [graded({"picks": PICKS[:count]})[0].reward for count in range(len(PICKS) + 1)]
    assert rewards == sorted(rewards)
    assert set(rewards) == {round(n / 20, 3) for n in range(21)}
    assert not any(graded({"picks": PICKS[:count]})[0].passed for count in (0, 50, len(PICKS) - 1))


def test_a_run_that_always_picks_the_first_option_fails(graded):
    session = Session()
    while "The run is over" not in (said := pick(session, 1).content[0].text):
        assert said
    verdict, _ = graded(session.export())
    assert not verdict.passed and verdict.reward < 0.5


@pytest.mark.parametrize("number", [0, -1, 999, None, "1", 1.0, True, [1]])
def test_a_refused_pick_costs_nothing_and_says_nothing(number):
    session = Session()
    pick(session, 1)
    answer = pick(session, number)
    assert answer.is_error
    assert answer.content[0].text == f"There is no option {number!r}. Nothing happened."
    assert session.export() == {"picks": [1]}


def test_the_agent_never_sees_the_seed_or_the_order(graded):
    session, other = Session(), Session()
    pick(session, 1)
    pick(other, 1)
    # The same position with another order still to come.
    other._game.game = other._game.game.imagine(1)
    assert session._game.game.fight.draw != other._game.game.fight.draw
    shown = session.call(ToolCall("look")).content[0].text
    assert shown == other.call(ToolCall("look")).content[0].text
    assert str(SEED) not in shown


@pytest.mark.parametrize(
    "record",
    [b"", b"{", b"[" * 100_000, [], {}, {"picks": 1}, {"picks": [0]}, {"picks": ["1"]}, {"picks": [1, 99]},
     {"picks": [True]}, {"picks": [1] * (MAX_PICKS + 1)}, {"picks": [*PICKS, 1]}],
)  # fmt: skip
def test_a_forged_record_gets_nothing(graded, record):
    verdict, _ = graded(record)
    assert (verdict.passed, verdict.reward) == (False, 0.0)


def test_the_prompt_has_the_games_own_rules():
    assert RULES.strip() in (TASK / "instruction.md").read_text(encoding="utf-8")


def test_a_position_can_be_drawn():
    assert new_game().render_png().startswith(b"\x89PNG")
