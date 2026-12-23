"""The broken bot is the reference bot with exactly the listed faults, and each of them costs wins."""

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
GAME = TASK.parents[1]
sys.path.insert(0, str(GAME / "environment"))

from deeproot.engine import Game  # noqa: E402

REFERENCE = (GAME / "reference_bot" / "bot.py").read_text()
NUMBERS = json.loads((GAME / "reference_bot" / "params.json").read_text())


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


bugs = load("fix_the_bot_bugs", TASK / "bugs.py")
NAMES = [name for name, _, _ in bugs.BUGS]


def play(source, seed, limit=5000):
    code = {"__name__": "submitted_bot", "__file__": "bot.py"}
    exec(source, code)
    game, bot = Game(seed), code["Bot"](NUMBERS)
    while game.status == "playing" and game.step_count < limit:
        action = bot.act(json.loads(json.dumps(game.observe())))
        try:
            game.step(action["name"], action.get("args"))
        except ValueError:
            game.step("wait")
    return game.status == "won"


def test_the_shipped_bot_has_exactly_the_listed_faults():
    assert bugs.BROKEN.read_text() == bugs.break_it(REFERENCE)
    assert len(NAMES) == len(set(NAMES)) == 5


def test_nothing_in_the_workspace_gives_the_faults_away():
    source = bugs.BROKEN.read_text()
    assert not re.search(r"\b(bug|fault|broken)\b", source, re.IGNORECASE)
    assert not re.search(r"\b(FIXME|TODO)\b", source)
    copied = [line.split()[1] for line in (TASK / "task/workspace/Dockerfile").read_text().splitlines()
              if line.startswith("COPY")]  # fmt: skip
    base = "playtest_environments/pl/playglutamate/deeproot/"
    assert copied == [
        "interfaces",
        base + "environment/deeproot",
        base + "environment/GAME.md",
        base + "derived_tasks/fix_the_bot/task/workspace/bot",
    ]


def test_the_numbers_and_the_solution_are_the_reference():
    assert json.loads((TASK / "task/workspace/bot/params.json").read_text()) == NUMBERS
    for name in ("bot.py", "params.json"):
        assert (TASK / "task/solution/bot" / name).read_text() == (GAME / "reference_bot" / name).read_text()


@pytest.mark.parametrize("name", NAMES)
def test_each_fault_alone_loses_games(name):
    """Seeds that the reference bot wins. A pass needs 32 wins of 40, so one fault left in must cost more."""
    seeds = range(7000, 7012)
    good = [seed for seed in seeds if play(REFERENCE, seed)][:8]
    wins = sum(play(bugs.break_it(REFERENCE, (name,)), seed) for seed in good)
    assert len(good) == 8
    assert wins <= 5


@pytest.mark.parametrize("name", ["verify.py", "jail.py", "play_bot.py"])
def test_the_grader_is_the_one_of_build_the_bot(name):
    other = TASK.parent / "build_the_bot" / "task" / "verifier" / name
    assert (TASK / "task" / "verifier" / name).read_text() == other.read_text()


def test_the_two_tasks_use_different_worlds():
    ours = load("fix_the_bot_rules", TASK / "task" / "verifier" / "rules.py")
    theirs = load("fix_the_bot_other_rules", TASK.parent / "build_the_bot/task/verifier/rules.py")
    assert len(set(ours.SEEDS)) == len(ours.SEEDS) == 40
    assert not set(ours.SEEDS) & set(theirs.SEEDS)
    assert all(2**44 < seed < 2**48 for seed in ours.SEEDS)
