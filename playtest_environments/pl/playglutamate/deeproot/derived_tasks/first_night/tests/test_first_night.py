import json
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
sys.path[:0] = [str(p) for p in (ENVIRONMENT, TASK / "shared", TASK / "session", TASK / "verifier")]

from deeproot.blocks import RECIPES  # noqa: E402
from deeproot.engine import Game  # noqa: E402
from night_rules import DAWN, GOALS, SEED  # noqa: E402
from night_session import TOOLS, NightSession, View  # noqa: E402
from night_verify import grade  # noqa: E402

from interfaces import ToolCall  # noqa: E402

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))


def use(session, tool, **arguments):
    return session.call(ToolCall(tool, arguments))


def said(session, tool, **arguments):
    return use(session, tool, **arguments).content[0].text


def solve(entries):
    session = NightSession()
    for entry in entries:
        assert not session.call(ToolCall.from_json(entry)).is_error
    return session


@pytest.fixture
def graded(tmp_path):
    def run(record):
        file = tmp_path / "session.json"
        file.write_bytes(record if isinstance(record, bytes) else json.dumps(record).encode())
        return grade(file)

    return run


def wait_for_the_end(session):
    while not session.over:
        use(session, "wait", steps=100)
    return session


def test_the_solution_reaches_every_goal(graded):
    session = solve(SOLUTION)
    assert session.over and "4 of 4 goals" in said(session, "look")
    verdict, replay = graded(session.export())
    assert (verdict.passed, verdict.reward) == (True, 1.0)
    assert verdict.metrics == {"steps": DAWN, "alive": True, "health": 20, "food": verdict.metrics["food"]}
    assert len(replay.meta["run"]["actions"]) == DAWN and len(replay.steps) <= 61


def test_the_night_is_a_real_danger(graded):
    """The same tools without the shelter, and doing nothing at all, both end in the night."""
    tools_made = next(i for i, e in enumerate(SOLUTION) if e["arguments"] == {"item": "stone_pick"}) + 1
    verdict, _ = graded(wait_for_the_end(solve(SOLUTION[:tools_made])).export())
    assert (verdict.passed, verdict.reward, verdict.metrics["alive"]) == (False, 0.75, False)
    assert verdict.metrics["steps"] == 507
    idle, _ = graded(wait_for_the_end(NightSession()).export())
    assert (idle.reward, idle.metrics["steps"], idle.metrics["alive"]) == (0.0, 465, False)


def test_each_goal_counts_and_stopping_early_is_not_surviving(graded):
    rewards = []
    for count in range(len(SOLUTION) + 1):
        verdict, _ = graded(solve(SOLUTION[:count]).export())
        rewards.append(verdict.reward)
        assert verdict.passed == (count == len(SOLUTION))
    assert sorted(set(rewards)) == [0.0, 0.25, 0.5, 0.75, 1.0] and rewards == sorted(rewards)


@pytest.mark.parametrize(
    "record",
    [
        b"", b"{", b"[" * 100_000, [], {}, {"steps": "wait"}, {"steps": [["fly", {}]]}, {"steps": [["wait"]]},
        {"steps": [["move", {"dir": 3}]]}, {"steps": [["wait", {}]] * (DAWN + 1)},
        {"steps": [["mine", {"at": 1}]]}, {"steps": [["wait", {}]] * 700},
        {"steps": [], "milestones": list(GOALS)},
    ],
)  # fmt: skip
def test_a_forged_record_gets_nothing(graded, record):
    verdict, _ = graded(record)
    assert (verdict.passed, verdict.reward) == (False, 0.0)


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("fly", {}), ("walk", {}), ("walk", {"x": "3", "z": 4}), ("walk", {"x": True, "z": 4}),
        ("mine", {"x": 1, "y": 2}), ("mine", {"x": 1.5, "y": 2, "z": 3}), ("craft", {"item": "house"}),
        ("craft", {"item": ["plank"]}), ("place", {"block": "air", "x": 1, "y": 1, "z": 1}), ("eat", {}),
        ("wait", {"steps": 0}), ("wait", {"steps": 101}), ("wait", {"steps": None}),
    ],
)  # fmt: skip
def test_nonsense_costs_no_time(tool, arguments):
    session = NightSession()
    assert use(session, tool, **arguments).is_error
    assert session.export() == {"steps": []}


def test_far_away_places_are_answered_in_words():
    session = NightSession()
    for x, y, z in ((-5, -5, -5), (10**12, 0, 0), (34, 200, 33)):
        assert "did not work" in said(session, "mine", x=x, y=y, z=z)
        assert "did not work" in said(session, "place", block="dirt", x=x, y=y, z=z)
        assert "You" in said(session, "walk", x=x, z=z)


def test_looking_is_free_and_gives_nothing_away():
    session = NightSession()
    text = said(session, "look")
    assert session.export() == {"steps": []}
    assert "seed" not in text.lower() and "log at 37, 29, 32" in text
    # Everything in it comes from what a player may know.
    view = View(session.game)
    x, y, z = view.me
    assert view.letter((x, y + 7, z)) == "" and view.letter((x + 9, y, z)) == ""


def test_walking_goes_where_it_says():
    session = NightSession()
    for x, z in ((37, 35), (30, 33), (34, 40)):
        assert f"You are at {x}," in said(session, "walk", x=x, z=z)
        assert (session.game.players[0].x, session.game.players[0].z) == (x, z)
        assert session.game.players[0].health == 20


def test_nothing_can_be_played_after_the_end():
    session = solve(SOLUTION)
    before = len(session.export()["steps"])
    assert "The task is over" in said(session, "wait", steps=5)
    assert len(session.export()["steps"]) == before == DAWN


def test_the_prompt_tells_the_truth():
    text = (TASK / "instruction.md").read_text(encoding="utf-8")
    for item in ("plank", "workbench", "wood_pick", "stone_pick", "wood_axe", "stone_sword"):
        [row] = [line for line in text.splitlines() if line.startswith(f"| `{item}`")]
        for name, count in RECIPES[item].needs:
            assert f"{count} {name}" in row
        assert ("placed workbench" in row) == bool(RECIPES[item].station)
    assert all(f"`{tool.name}`" in text for tool in TOOLS) and all(f"`{goal}`" in text for goal in GOALS)
    game = Game(SEED)
    game.step_count = 359
    assert not game.is_night
    game.step_count = 360
    assert game.is_night


def test_surviving_counts_without_the_goals_before_it(graded):
    """Somebody who only digs in, by hand, reaches one goal of the four."""
    session = NightSession()
    x, y, z = session.game.observe()["pos"]
    for down in (1, 2, 3):
        use(session, "mine", x=x, y=y - down, z=z)
    # Two deep is not enough: nothing solid would be beside the lid.
    use(session, "place", block="dirt", x=x, y=y - 1, z=z)
    wait_for_the_end(session)
    assert "1 of 4 goals: first_night" in said(session, "look")
    verdict, _ = graded(session.export())
    assert (verdict.passed, verdict.reward) == (False, 0.25)
    assert [check.passed for check in verdict.checks] == [False, False, False, True]


def test_a_workbench_out_of_reach_is_explained():
    last = next(i for i, e in enumerate(SOLUTION) if e["arguments"] == {"item": "wood_pick"})
    session = solve(SOLUTION[:last])
    session.game.players[0].y += 9
    refused = said(session, "craft", item="wood_pick")
    assert "at most 4 blocks to the side, and at most 3 above or 2 below your feet" in refused
