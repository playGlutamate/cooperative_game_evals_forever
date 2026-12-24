"""The rule for answers against every hostile line. `run_hostile.py` does it with the real graders."""

import json
import random
import sys
from pathlib import Path

import pytest

GAME = Path(__file__).resolve().parents[2]
TASKS = GAME / "derived_tasks"
sys.path[:0] = [str(GAME / "graders"), str(GAME / "environment"), str(TASKS / "strange_worms/task/shared")]

from answers import ARGUMENTS, understood  # noqa: E402
from deeproot.blocks import FOOD, PLACEABLE, RECIPES  # noqa: E402
from deeproot.engine import TOGETHER_ACTIONS, Game  # noqa: E402
from hostile import LINES, TACTICS_LINES  # noqa: E402
from strange import Tactics  # noqa: E402

from interfaces.serialization import canonical_json  # noqa: E402

RUNNERS = (
    "build_the_bot",
    "fix_the_bot",
    "help_a_stranger",
    "night_bot",
    "safe_till_dawn",
    "two_bots_one_world",
)


def parsed(line):
    """As `jail.py` reads it."""
    try:
        return json.loads(line.encode("utf-8", "surrogatepass"))
    except (ValueError, RecursionError):
        return None


def step(game, action, player=0):
    """As `verify.py` plays it."""
    try:
        if action is None:
            raise ValueError
        game.step(action["name"], action["args"], player)
    except ValueError:
        game.step("wait", {}, player)


@pytest.mark.parametrize("players", [1, 2])
@pytest.mark.parametrize("number", range(len(LINES)))
def test_no_hostile_line_gets_past_the_rule(number, players):
    action = understood(parsed(LINES[number]))
    assert len(canonical_json(action).encode("utf-8")) < 700
    game = Game(5, players)
    for player in range(players):
        step(game, action, player)
    assert game.step_count == 1
    canonical_json(game.to_json()).encode("utf-8")


def test_the_rule_lets_real_actions_through():
    for action in (
        {"name": "move", "args": {"dir": "north"}},
        {"name": "mine", "args": {"at": [1, 2, 3]}},
        {"name": "attack", "args": {"id": 7}},
        {"name": "wait", "args": {"say": "The heartroot is là-bas"}},
        {"name": "wait", "args": {}},
    ):
        assert understood(action) == action
    assert understood({"name": "wait"}) == {"name": "wait", "args": {}}
    assert understood({"name": "wait", "args": None, "why": 1}) == {"name": "wait", "args": {}}
    assert understood({"name": "wait", "args": {"at": None, "x": 1}}) == {"name": "wait", "args": {}}


def test_plain_answers_never_break_the_engine():
    """The rule lets odd but plain ones through. The engine may refuse them with a ValueError only."""
    rng = random.Random(1)
    odd = ["", "north", "up", "x" * 100, 0, -1, 10**6, -(10**6), [0, 0, 0], [63, 47, 63], [64, 48, 64]]
    odd += [[-1, 5, 5], [10**6] * 3, *RECIPES, *FOOD, *PLACEABLE]
    for seed in range(4):
        game = Game(seed, 2)
        for _ in range(1500):
            for player in (0, 1):
                args = {name: rng.choice(odd) for name in ARGUMENTS if rng.random() < 0.4}
                action = understood({"name": rng.choice(TOGETHER_ACTIONS), "args": args})
                assert action is not None
                step(game, action, player)


@pytest.mark.parametrize("task", RUNNERS)
def test_every_grader_has_this_rule(task):
    verifier = TASKS / task / "task" / "verifier"
    assert (verifier / "answers.py").read_text() == (GAME / "graders" / "answers.py").read_text()
    source = (verifier / "verify.py").read_text()
    assert "from answers import understood" in source
    assert "def understood" not in source


def test_the_grader_of_the_islands_has_this_rule_too():
    """It reads what goes into a craft as well, in a file of its own."""
    task = TASKS / "strange_island" / "task"
    assert (task / "verifier" / "answers.py").read_text() == (GAME / "graders" / "answers.py").read_text()
    assert (
        "from answers import LARGEST_NUMBER, understood" in (task / "shared" / "understanding.py").read_text()
    )
    assert "action_of(answer)" in (task / "verifier" / "verify.py").read_text()


@pytest.mark.parametrize("line", [*LINES, *TACTICS_LINES])
def test_no_hostile_line_is_taken_for_tactics(line):
    answer = parsed(line)
    for data in (answer, *(answer.values() if isinstance(answer, dict) else ())):
        with pytest.raises(ValueError):
            Tactics.read(data)
